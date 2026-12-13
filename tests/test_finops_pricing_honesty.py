"""Tests for S1-04 FinOps pricing honesty, bounded prefix fallback, and DOC-15 doctor warnings."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_device  # noqa: E402
import cns_doctor  # noqa: E402
import cns_finops  # noqa: E402
import cns_finops_parsers  # noqa: E402
import cns_llm_router  # noqa: E402
import epic as epic_mod  # noqa: E402


def _init_git_repo(tmp_path: Path, name: str = "honesty_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], capture_output=True, text=True, check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], capture_output=True, text=True, check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "tester@example.com"], capture_output=True, text=True, check=True)
    (repo / ".gitignore").write_text(".cns-local/\n.eos-local/\n", encoding="utf-8")
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        f"repo_id: {name}\napproval_authority: Owner\nworktree:\n  enabled: false\nvalidate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Test Epic", light=False)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], capture_output=True, text=True, check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], capture_output=True, text=True, check=True)
    return repo, ep_dir


def _write_verified_card(ep_dir: Path, card_id: str, *, tool: str = "codex", model: str = "gpt-5.3") -> None:
    ev_dir = ep_dir / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    log_path = ev_dir / f"verify-{card_id}.log"
    log_path.write_text("Status: PASS\nExit Code: 0\n", encoding="utf-8")
    digest = hashlib.sha256(log_path.read_bytes()).hexdigest()
    (ep_dir / "_cns" / "work" / f"{card_id}.md").write_text(
        f"---\n"
        f"id: {card_id}\n"
        f'title: "Verified {card_id}"\n'
        f"stage: {card_id.split('-')[0]}\n"
        f"status: done\n"
        f"writer_tool: {tool}\n"
        f"writer_model: {model}\n"
        f"evidence:\n"
        f"  - evidence/verify-{card_id}.log\n"
        f"evidence_hashes:\n"
        f"  evidence/verify-{card_id}.log: sha256:{digest}\n"
        f"---\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Repro #2: Unmetered verified cards must NEVER emit $0 / 0.0 / $0.000
# ---------------------------------------------------------------------------


def test_repro2_unmetered_verified_cards_emit_null_and_no_telemetry(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_repo(tmp_path, "repro2_repo")
    _write_verified_card(ep_dir, "S1-01", tool="antigravity", model="gemini-4-neon-high")
    cns_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_001_TST/S1-01",
        tokens=0,
        cost_usd=0.0,
        cost_source="unattributed",
        tool="antigravity",
        model="gemini-4-neon-high",
        stage="S1",
        attempt_outcome="verified_done",
    )

    lb = cns_finops.compute_finops_leaderboard(repo)
    assert lb["summary"]["has_cost_telemetry"] is False
    assert lb["summary"]["verified_cost_usd"] is None
    assert lb["summary"]["rework_cost_usd"] is None
    assert lb["summary"]["unattributed_cost_usd"] is None
    assert lb["summary"]["total_cost_usd"] is None
    row = lb["rows"][0]
    assert row["has_cost_telemetry"] is False
    assert row["cost_per_verified_card_usd"] is None
    assert row["verified_cost_usd"] is None
    assert row["rework_cost_usd"] is None
    assert row["unattributed_cost_usd"] is None

    # JSON serialization preserves null, never 0.0
    serialized = json.loads(json.dumps(lb))
    assert serialized["rows"][0]["cost_per_verified_card_usd"] is None
    assert serialized["summary"]["verified_cost_usd"] is None

    # Share card and CLI text helpers render No telemetry / — instead of $0.000 / $0.0000
    share_md = cns_finops.format_share_card(lb, repo_root=repo, anonymize=True)
    assert "No telemetry" in share_md
    assert "—" in share_md
    assert "$0.000" not in share_md

    cli_txt = cns_finops.format_leaderboard_text(lb)
    assert "No telemetry" in cli_txt
    assert "$0.0000" not in cli_txt

    u24 = cns_device.summarize_rolling_24h_usage(repo)
    assert u24["has_cost_telemetry_24h"] is False
    show_txt = cns_finops.format_usage_show_text(repo, u24, {}, ledger_path=".cns-local/usage_ledger.json")
    assert "No telemetry" in show_txt
    assert "cost_usd_24h: $0" not in show_txt


# ---------------------------------------------------------------------------
# Repro #3: Unknown model token events are unpriced (never $0 priced telemetry)
# ---------------------------------------------------------------------------


def test_repro3_unknown_model_tokens_unpriced_and_tracked_in_rollup(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_repo(tmp_path, "repro3_repo")
    _write_verified_card(ep_dir, "S1-01", tool="claude", model="claude-sonnet-4-7")

    est = cns_finops.estimate_event_cost(
        repo,
        model="claude-sonnet-4-7",
        tool="claude",
        input_tokens=50_000,
        output_tokens=10_000,
    )
    assert est["cost_usd"] is None
    assert est["unpriced"] is True
    assert est["cost_source"] == "unattributed"
    assert est["matched_model"] == ""
    assert any("claude-sonnet-4-7" in w for w in est["pricing_warnings"])

    rec = cns_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_001_TST/S1-01",
        tool="claude",
        model="claude-sonnet-4-7",
        input_tokens=50_000,
        output_tokens=10_000,
        attempt_outcome="verified_done",
    )
    assert rec["unpriced"] is True
    assert rec["cost_source"] == "unattributed"
    assert rec["event"]["cost_usd"] is None
    assert rec["event"]["unpriced"] is True

    # Live leaderboard marks unpriced token-only events as has_cost_telemetry=False
    lb = cns_finops.compute_finops_leaderboard(repo)
    assert lb["summary"]["has_cost_telemetry"] is False
    assert lb["summary"]["unpriced_events"] == 1
    assert lb["summary"]["unpriced_tokens"] == 60_000
    assert lb["summary"]["unpriced_models"] == ["claude-sonnet-4-7"]
    assert lb["rows"][0]["has_cost_telemetry"] is False
    assert lb["rows"][0]["cost_per_verified_card_usd"] is None
    assert lb["rows"][0]["unpriced_events"] == 1
    assert lb["rows"][0]["unpriced_tokens"] == 60_000

    # Rollup archiving also preserves unpriced_events & unpriced_tokens
    rollup = cns_finops.archive_pruned_events(repo, [rec["event"]])
    assert rollup["summary"]["unpriced_events"] == 1
    assert rollup["summary"]["unpriced_tokens"] == 60_000

    # format_usage_record_text avoids printing $0
    u24 = cns_device.summarize_rolling_24h_usage(repo)
    assert u24["has_cost_telemetry_24h"] is False
    assert u24["unpriced_events_24h"] == 1
    assert u24["unpriced_tokens_24h"] == 60_000
    rec_txt = cns_finops.format_usage_record_text(
        rec["event"],
        u24,
        cost_source=rec["cost_source"],
        pricing_warnings=rec["pricing_warnings"],
    )
    assert "unpriced (No telemetry)" in rec_txt
    assert "cost_usd=$0" not in rec_txt


# ---------------------------------------------------------------------------
# Repro #4: gpt-5.3 explicit rates + bounded prefix fallback + router tiers
# ---------------------------------------------------------------------------


def test_repro4_gpt53_explicit_and_bounded_snapshot_prefix_fallback(tmp_path: Path) -> None:
    repo, _ep_dir = _init_git_repo(tmp_path, "repro4_repo")

    # 1. Explicit gpt-5.3 and gpt-5.3-codex rates (never falling back to gpt-5!)
    est_53 = cns_finops.estimate_event_cost(
        repo,
        model="gpt-5.3",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est_53["matched_model"] == "gpt-5.3"
    assert est_53["cost_source"] == "estimated_fallback"
    assert est_53["match_type"] == "exact"
    assert est_53["cost_usd"] == pytest.approx(3.15)  # 1.75 + 1.40 (vs gpt-5 1.25 + 1.00 = 2.25)

    est_53c = cns_finops.estimate_event_cost(
        repo,
        model="gpt-5.3-codex-high",
        tool="codex",
        input_tokens=1_000_000,
        output_tokens=100_000,
    )
    assert est_53c["matched_model"] == "gpt-5.3-codex"
    assert est_53c["cost_source"] == "estimated_fallback"
    assert est_53c["cost_usd"] == pytest.approx(3.15)

    # 2. Version bumps (.9) and variant/tier suffixes (-mini, -nano, -pro, -flash, -lite, -haiku,
    #    -sonnet, -opus, -codex, -turbo, -thinking) must NEVER silently fall back to base key!
    for rejected in (
        "gpt-5.9",
        "gpt-6-mini",
        "gpt-6-nano",
        "gpt-6-pro",
        "gpt-6-flash",
        "gpt-6-lite",
        "gpt-6-haiku",
        "gpt-6-sonnet",
        "gpt-6-opus",
        "gpt-6-codex",
        "gpt-6-turbo",
        "gpt-6-thinking",
        "gpt-6:thinking",
        "gpt-6-20260101-mini",
    ):
        est_rej = cns_finops.estimate_event_cost(
            repo,
            model=rejected,
            tool="codex",
            input_tokens=10_000,
            output_tokens=1_000,
        )
        assert est_rej["unpriced"] is True, f"{rejected} should be unpriced, got {est_rej}"
        assert est_rej["cost_usd"] is None, f"{rejected} should have cost_usd=None"
        assert est_rej["cost_source"] == "unattributed"
        assert est_rej["matched_model"] == ""

    # 3. Valid dated snapshots / -latest / @tag / :tag DO match and tag cost_source='prefix_fallback'
    for snap_model, expected_base in (
        ("claude-sonnet-4-5-20250929", "claude-sonnet-4-5"),
        ("gpt-5-2025-04-14", "gpt-5"),
        ("gpt-5.3-2026-02-01", "gpt-5.3"),
        ("gpt-6-latest", "gpt-6"),
        ("gpt-6@20260301", "gpt-6"),
        ("gpt-6:nitro", "gpt-6"),
    ):
        est_pf = cns_finops.estimate_event_cost(
            repo,
            model=snap_model,
            tool="codex",
            input_tokens=100_000,
            output_tokens=10_000,
        )
        assert est_pf["cost_source"] == "prefix_fallback", f"{snap_model} -> {est_pf}"
        assert est_pf["match_type"] == "prefix_fallback"
        assert est_pf["matched_model"] == expected_base
        assert est_pf["unpriced"] is False
        assert est_pf["cost_usd"] is not None and est_pf["cost_usd"] > 0.0
        assert any(
            expected_base in w and snap_model in w and "prefix_fallback" in w
            for w in est_pf["pricing_warnings"]
        ), est_pf["pricing_warnings"]

    # Prefix-fallback events persist cleanly into usage_ledger.json and leaderboard
    rec_pf = cns_finops_parsers.record_explicit_usage(
        repo,
        tool="claude",
        model="claude-sonnet-4-5-20250929",
        input_tokens=100_000,
        output_tokens=10_000,
    )
    assert rec_pf["cost_source"] == "prefix_fallback"
    lb_pf = cns_finops.compute_finops_leaderboard(repo)
    assert lb_pf["summary"]["prefix_fallback_events"] == 1
    assert lb_pf["summary"]["prefix_fallback_models"] == ["claude-sonnet-4-5-20250929"]

    # 4. Sibling router tier inference respects tier boundaries (-mini/-nano stay "low", not "frontier")
    assert cns_llm_router.infer_cost_tier("openai", "gpt-5-mini") == "low"
    assert cns_llm_router.infer_cost_tier("openai", "gpt-6-mini") == "low"
    assert cns_llm_router.infer_cost_tier("openai", "o4-mini") == "low"
    assert cns_llm_router.infer_cost_tier("openai", "gpt-5.3") == "frontier"
    assert cns_llm_router.infer_cost_tier("openai", "gpt-6") == "frontier"
    assert cns_llm_router.infer_cost_tier("ollama", "qwen2.5:14b") == "zero"


# ---------------------------------------------------------------------------
# DOC-15: Doctor warning for unpriced & prefix-fallback models (silent when clean)
# ---------------------------------------------------------------------------


def test_doc15_surfaces_unpriced_and_prefix_fallback_models_and_stays_silent_when_clean(tmp_path: Path) -> None:
    repo, _ep_dir = _init_git_repo(tmp_path, "doc15_honesty_repo")

    # 1. Clean repo (and even 0-token lifecycle marker) emits ZERO DOC-15 warnings
    cns_finops_parsers.record_explicit_usage(
        repo,
        card_uid="EPIC_001_TST/S1-01",
        tokens=0,
        cost_usd=0.0,
        cost_source="unattributed",
        tool="antigravity",
        model="",
    )
    rep_clean = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert not any(f["code"] == "DOC-15" for f in rep_clean["findings"]), rep_clean["findings"]

    # 2. Recording an unpriced token event and a prefix-fallback event triggers DOC-15 warning listing both
    cns_finops_parsers.record_explicit_usage(
        repo,
        tool="claude",
        model="claude-sonnet-4-7",
        input_tokens=5000,
        output_tokens=1000,
    )
    cns_finops_parsers.record_explicit_usage(
        repo,
        tool="codex",
        model="gpt-5-2025-04-14",
        input_tokens=5000,
        output_tokens=1000,
    )
    rep_warn = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    doc15 = [
        f for f in rep_warn["findings"] if f["code"] == "DOC-15" and f["category"] == "finops_unpriced_models"
    ]
    assert len(doc15) == 1
    assert doc15[0]["severity"] == "warning"
    assert "claude-sonnet-4-7" in doc15[0]["summary"]
    assert "gpt-5-2025-04-14" in doc15[0]["summary"]
    assert doc15[0]["details"]["unpriced_models"] == ["claude-sonnet-4-7"]
    assert doc15[0]["details"]["prefix_fallback_models"] == ["gpt-5-2025-04-14"]
