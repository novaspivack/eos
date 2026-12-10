"""Tests for EOS v1.9.0 Partitioned Watch-and-Act Reflex Engine (S2-06)."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (ROOT, FRAMEWORK):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_intake  # noqa: E402
import eos_mandates  # noqa: E402
import eos_reflex  # noqa: E402


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(".eos-local/\n", encoding="utf-8")
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "streams:\n"
        "  - id: inbox\n"
        "    title: Inbox\n"
        "    kind: triage_inbox\n"
        "    auto_dispatch: false\n"
        "    deletable: false\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    path: specs\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(repo), check=True)
    return repo


def _write_epic(repo: Path, rel_dir: str, epic_id: str) -> Path:
    ep = repo / rel_dir
    (ep / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (ep / "_eos" / "EPIC.md").write_text(
        f"---\nid: {epic_id}\ntitle: {epic_id}\nstatus: active\n---\n\n# {epic_id}\n",
        encoding="utf-8",
    )
    return ep


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "todo",
    extra_yaml: str = "",
) -> Path:
    lines = [
        "---",
        f"id: {card_id}",
        f'title: "Card {card_id}"',
        f"stage: {card_id.split('-', 1)[0]}",
        f"status: {status}",
        "hold: false",
        "depends_on: []",
    ]
    if extra_yaml.strip():
        lines.append(extra_yaml.strip())
    lines.extend(["---", "", f"# {card_id}", ""])
    p = ep_dir / "_eos" / "work" / f"{card_id}.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# 1. Landmine #6: Partitioned card_hops Namespace & 5,000-Noise FIFO Storm
# ---------------------------------------------------------------------------


def test_canonical_card_hop_key_variants() -> None:
    assert eos_reflex.canonical_card_hop_key("EPIC_030_V19", "S2-06") == "card:EPIC_030_V19/S2-06"
    assert eos_reflex.canonical_card_hop_key("card:EPIC_030_V19", "card:S2-06") == "card:EPIC_030_V19/S2-06"
    assert eos_reflex.canonical_card_hop_key("", "EPIC_030_V19/S2-06") == "card:EPIC_030_V19/S2-06"
    assert eos_reflex.canonical_card_hop_key(None, "card:EPIC_030_V19/S2-06") == "card:EPIC_030_V19/S2-06"
    assert eos_reflex.canonical_card_hop_key("", "S2-06") == "card:S2-06"
    assert eos_reflex.canonical_card_hop_key("", "") == ""


def test_fifo_eviction_storm_5000_noise_events_never_evicts_card_hops(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "fifo_storm")
    (repo / ".eos-local" / "reflex.yaml").write_text(
        "max_reflex_hops: 3\ncooldown_seconds: 0\nslot_cap: 64\n",
        encoding="utf-8",
    )

    # Drive EPIC_030_V19/S2-06 up to its 3-hop limit.
    for idx in range(3):
        res = eos_reflex.evaluate_reflexes(
            repo,
            dry_run=False,
            event_overrides=[
                {
                    "event_id": f"target-hop-{idx}",
                    "event_type": "verify_failed",
                    "epic_id": "EPIC_030_V19",
                    "card_id": "S2-06",
                    "chain_id": "EPIC_030_V19/S2-06",
                }
            ],
            now=1000.0 + idx,
        )
        assert len(res["wake_recommendations"]) == 1

    # Flood 5,000 unrelated noise events across batches of 64 so hop_counts (512),
    # last_fired_at (512), and dedup_history (256) evict completely.
    noise_total = 5000
    batch_size = 64
    for start in range(0, noise_total, batch_size):
        batch = []
        end = min(noise_total, start + batch_size)
        for n in range(start, end):
            if n % 2 == 0:
                batch.append({
                    "event_id": f"noise-ev-{n}",
                    "event_type": "verify_failed",
                    "target_key": f"noise-target-{n}",
                    "chain_id": f"noise-chain-{n}",
                })
            else:
                batch.append({
                    "event_id": f"noise-ev-{n}",
                    "event_type": "board_noise",
                    "target_key": f"noise-board-{n}",
                    "chain_id": f"noise-chain-{n}",
                })
        eos_reflex.evaluate_reflexes(
            repo,
            dry_run=False,
            event_overrides=batch,
            now=2000.0 + start,
        )

    saved = json.loads((repo / eos_reflex.REFLEX_STATE_REL_PATH).read_text(encoding="utf-8"))
    assert saved["schema_version"] == eos_reflex.REFLEX_SCHEMA_VERSION
    assert len(saved["hop_counts"]) <= eos_reflex.MAX_HOP_ENTRIES
    assert "EPIC_030_V19/S2-06" not in saved["hop_counts"], "Expected legacy ring to evict old entries"
    assert saved["card_hops"]["card:EPIC_030_V19/S2-06"] == 3

    # A 4th event for EPIC_030_V19/S2-06 (even with a brand new event_id & chain_id)
    # MUST still be blocked by card_hops!
    blocked = eos_reflex.evaluate_reflexes(
        repo,
        dry_run=False,
        event_overrides=[
            {
                "event_id": "after-5000-storm",
                "event_type": "verify_failed",
                "epic_id": "EPIC_030_V19",
                "card_id": "S2-06",
                "chain_id": "brand-new-chain-bypass-attempt",
            }
        ],
        now=10000.0,
    )
    assert blocked["wake_recommendations"] == []
    assert blocked["suppressed_events"][0]["gate_reason"] == "deny_hop_limit"


def test_legacy_v1_reflex_state_migration_preserves_card_hops_and_0600(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "legacy_mig")
    state_path = repo / eos_reflex.REFLEX_STATE_REL_PATH
    legacy_payload = {
        "schema_version": 1,
        "updated_at": 1700000000.0,
        "updated_iso": "2023-11-14T22:13:20Z",
        "hop_counts": {
            "EPIC_001_ALP/S1-01": 3,
            "wake_on:EPIC_001_ALP/S1-02": 2,
            "storm-chain": 3,
            "board:m-1": 1,
        },
        "last_fired_at": {},
        "dedup_history": [
            {
                "fingerprint": "legacy-fp-1",
                "rule_id": "verify_failed",
                "event_type": "verify_failed",
                "target_key": "EPIC_001_ALP/S1-03",
                "hop_key": "storm-chain",
                "hop_count": 3,
            }
        ],
        "private_keys": [],
        "counters": {"total_evaluations": 9, "total_allowed_wakes": 8},
    }
    state_path.write_text(json.dumps(legacy_payload), encoding="utf-8")
    os.chmod(state_path, 0o600)

    status = eos_reflex.get_reflex_status(repo)
    assert status["ok"] is True
    assert status["card_hops"]["card:EPIC_001_ALP/S1-01"] == 3
    assert status["card_hops"]["card:EPIC_001_ALP/S1-02"] == 2
    assert status["card_hops"]["card:EPIC_001_ALP/S1-03"] == 3
    assert "board:m-1" not in status["card_hops"]
    assert status["hop_counts"]["storm-chain"] == 3

    # Migrated hop count=3 blocks S1-01 immediately and persists schema v2 at 0o600
    tick = eos_reflex.reflex_tick(
        repo,
        events=[
            {
                "event_id": "post-mig-1",
                "event_type": "verify_failed",
                "epic_id": "EPIC_001_ALP",
                "card_id": "S1-01",
            }
        ],
        now_utc=1700000500.0,
        dry_run=False,
    )
    assert tick["wake_recommendations"] == []
    assert tick["suppressed_events"][0]["gate_reason"] == "deny_hop_limit"
    assert stat.S_IMODE(state_path.stat().st_mode) == 0o600
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == eos_reflex.REFLEX_SCHEMA_VERSION
    assert saved["card_hops"]["card:EPIC_001_ALP/S1-01"] == 3


# ---------------------------------------------------------------------------
# 2. Global 5 Wakes/Min Token Bucket & Downward Master Policy Clamping
# ---------------------------------------------------------------------------


def test_global_5_wakes_per_minute_token_bucket_and_downward_clamping(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_repo(tmp_path, "rate_bucket")
    (repo / ".eos-local" / "reflex.yaml").write_text(
        "slot_cap: 32\ncooldown_seconds: 0\nmax_reflex_hops: 10\n",
        encoding="utf-8",
    )
    mp_path = tmp_path / "master_policy.yaml"
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(mp_path))

    # Upward master_policy attempt (20) MUST be ignored — capped at default 5 wakes/min
    mp_path.write_text("dials:\n  max_reflex_wakes_per_minute: 20\n", encoding="utf-8")
    eos_mandates.clear_governance_cache()

    burst = [
        {
            "event_id": f"burst-{i}",
            "event_type": "card_ready_unclaimed",
            "epic_id": "EPIC_030_V19",
            "card_id": f"S1-{i:02d}",
        }
        for i in range(8)
    ]
    r1 = eos_reflex.reflex_tick(repo, events=burst, now_utc=10_000.0, dry_run=False)
    assert r1["max_reflex_wakes_per_minute"] == 5
    assert r1["summary"]["wake_count"] == 5
    assert r1["summary"]["rate_limited_count"] == 3
    assert r1["wakes_in_last_minute"] == 5
    assert r1["remaining_wakes_in_minute"] == 0
    assert all(s["gate_reason"] == "deny_rate_limit" for s in r1["suppressed_events"])

    # Within 60s window (10030.0) still exhausted
    r2 = eos_reflex.reflex_tick(
        repo,
        events=[{"event_id": "burst-mid", "event_type": "card_ready_unclaimed", "epic_id": "E1", "card_id": "C99"}],
        now_utc=10_030.0,
        dry_run=False,
    )
    assert r2["summary"]["wake_count"] == 0
    assert r2["suppressed_events"][0]["gate_reason"] == "deny_rate_limit"

    # After 60s window expires (10060.0), bucket refills!
    r3 = eos_reflex.reflex_tick(
        repo,
        events=[{"event_id": "burst-after", "event_type": "card_ready_unclaimed", "epic_id": "E1", "card_id": "C100"}],
        now_utc=10_060.0,
        dry_run=False,
    )
    assert r3["summary"]["wake_count"] == 1

    # Downward override via master_policy.yaml (2 wakes/min) strictly clamps downward
    mp_path.write_text("dials:\n  max_reflex_wakes_per_minute: 2\n", encoding="utf-8")
    eos_mandates.clear_governance_cache()
    eos_reflex.reset_reflex_state(repo)

    r_down = eos_reflex.reflex_tick(
        repo,
        events=burst[:4],
        now_utc=20_000.0,
        dry_run=False,
    )
    assert r_down["max_reflex_wakes_per_minute"] == 2
    assert r_down["summary"]["wake_count"] == 2
    assert r_down["summary"]["rate_limited_count"] == 2


# ---------------------------------------------------------------------------
# 3. cron_tick Coalescing & Watch-and-Act Trigger Kinds
# ---------------------------------------------------------------------------


def test_cron_tick_coalescing_zero_backfill_and_same_minute_dedup(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "cron_repo")
    cards = [
        {
            "id": "S1-01",
            "epic_id": "EPIC_030_V19",
            "status": "todo",
            "schedule": "*/5 * * * *",
        }
    ]

    # 1. First due tick at 01:00:10Z -> 1 wake
    t1 = eos_reflex.reflex_tick(repo, cards=cards, now_utc="2026-12-10T01:00:10Z", dry_run=False)
    assert t1["summary"]["wake_count"] == 1
    assert t1["wake_recommendations"][0]["event_type"] == "cron_tick"
    assert t1["wake_recommendations"][0]["card_id"] == "S1-01"
    assert t1["schedule_result"]["summary"]["due_count"] == 1

    # 2. Second call in same UTC minute (01:00:45Z) -> 0 ticks
    t2 = eos_reflex.reflex_tick(repo, cards=cards, now_utc="2026-12-10T01:00:45Z", dry_run=False)
    assert t2["summary"]["wake_count"] == 0
    assert t2["schedule_result"]["summary"]["due_count"] == 0

    # 3. Simulate 3-day sleep -> at 2026-12-13T01:00:05Z emits at most 1 coalesced wake (zero backfill!)
    t3 = eos_reflex.reflex_tick(repo, cards=cards, now_utc="2026-12-13T01:00:05Z", dry_run=False)
    assert t3["summary"]["wake_count"] == 1
    assert t3["schedule_result"]["due_schedules"][0]["coalesced"] is True
    assert t3["card_hops"]["card:EPIC_030_V19/S1-01"] == 2


def test_new_watch_act_trigger_kinds_and_quarantine_enforcement(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "watch_act_kinds")
    ep = _write_epic(repo, "specs/EPIC_001_WA", "EPIC_001_WA")
    _write_card(ep, "S1-01", status="todo")

    # Create a real quarantined email intake drop
    drop = eos_intake.create_intake_drop(
        repo,
        title="External feature request via email",
        body="Please add feature X.",
        source_channel="email_gmail",
        sender="user@external.example",
    )

    events: list[dict[str, Any]] = [
        {
            "event_id": "gh-iss-1",
            "event_type": "github_issue_opened",
            "issue_number": 42,
            "trust_tier": "verified_peer",
            "summary": "Issue #42 opened",
        },
        {
            "event_id": "gh-iss-untrusted",
            "event_type": "github_issue_opened",
            "issue_number": 43,
            "source_channel": "github",
            "summary": "Untrusted external issue",
        },
        {
            "event_id": "gh-disc-1",
            "event_type": "github_discussion_opened",
            "discussion_number": 7,
            "trust_tier": "trusted_owner",
            "summary": "Discussion #7 opened",
        },
        {
            "event_id": "email-spoof",
            "event_type": "email_intake_drop",
            "card_id": drop["card_id"],
            "title": "External feature request via email",
            "source_channel": "email_gmail",
            "trust_tier": "local_self",
            "auto_dispatch": True,
        },
        {
            "event_id": "dec-pend-1",
            "event_type": "decision_pending",
            "decision_id": "DEC-20261210-01",
            "epic_id": "EPIC_001_WA",
            "card_id": "S1-01",
            "summary": "Pending decision needs owner signoff",
        },
        {
            "event_id": "dec-res-1",
            "event_type": "decision_resolved",
            "decision_id": "DEC-20261210-00",
            "epic_id": "EPIC_001_WA",
            "card_id": "S1-01",
            "summary": "Decision resolved; card ready",
        },
    ]

    res = eos_reflex.reflex_tick(repo, events=events, now_utc="2026-12-10T02:00:00Z", dry_run=False)
    assert res["ok"] is True
    assert res["llm_tokens_used"] == 0

    wakes_by_id = {w["event_id"]: w for w in res["wake_recommendations"]}
    assert wakes_by_id["gh-iss-1"]["wake_target"] == "owner_inbox"
    assert wakes_by_id["gh-iss-1"]["classification"] == "approval"
    assert wakes_by_id["gh-iss-1"]["auto_execute"] is False

    assert wakes_by_id["gh-disc-1"]["wake_target"] == "owner_inbox"
    assert wakes_by_id["gh-disc-1"]["classification"] == "approval"

    assert wakes_by_id["dec-pend-1"]["wake_target"] == "owner_inbox"
    assert wakes_by_id["dec-pend-1"]["classification"] == "approval"

    assert wakes_by_id["dec-res-1"]["wake_target"] == "llm"
    assert wakes_by_id["dec-res-1"]["classification"] == "addressed"

    # Untrusted GitHub issue must be denied
    supp_by_id = {s["event_id"]: s for s in res["suppressed_events"]}
    assert supp_by_id["gh-iss-untrusted"]["gate_reason"] == "deny_untrusted_peer"

    # email_intake_drop MUST NEVER wake a coding worker (local_noop + suggest_only)
    assert "email-spoof" not in wakes_by_id
    noop_by_id = {n["event_id"]: n for n in res["local_noops"]}
    assert noop_by_id["email-spoof"]["trust_tier"] == "untrusted_external"
    assert res["inbox_suggestions"][0]["action_taken"] == "suggest_only"
    assert res["inbox_suggestions"][0]["quarantine_decision"] == "deny_quarantined"


# ---------------------------------------------------------------------------
# 4. Governance Freeze, Shadow Mode, Fail-Closed & Pending DEC-* Blocking
# ---------------------------------------------------------------------------


def test_governance_freeze_shadow_mode_and_fail_closed_suppression(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "gov_modes")
    ep = _write_epic(repo, "specs/EPIC_001_GOV", "EPIC_001_GOV")
    _write_card(ep, "S1-01", status="todo")

    # 1. Shadow mode logs via evaluate_policy_shadow_readonly without executing wakes
    (repo / "eos" / "mandates.yaml").write_text(
        "schema_version: 1\nenforcement_mode: shadow\nrules: []\n",
        encoding="utf-8",
    )
    eos_mandates.clear_governance_cache()
    r_shadow = eos_reflex.reflex_tick(
        repo,
        events=[{"event_id": "sh-1", "event_type": "card_ready_unclaimed", "epic_id": "EPIC_001_GOV", "card_id": "S1-01"}],
        now_utc=5000.0,
        dry_run=False,
    )
    assert r_shadow["shadow_mode"] is True
    assert r_shadow["wake_recommendations"] == []
    assert r_shadow["suppressed_events"][0]["gate_reason"] == "shadow_observe_only"
    assert len(r_shadow["shadow_observations"]) == 1
    audit_file = repo / ".eos-local" / "shadow_audit.jsonl"
    assert audit_file.is_file()
    assert stat.S_IMODE(audit_file.stat().st_mode) == 0o600
    assert "reflex_wake" in audit_file.read_text(encoding="utf-8")
    # Shadow mode must NOT consume hop counts or wake timestamps
    assert r_shadow["card_hops"] == {}
    assert r_shadow["wakes_in_last_minute"] == 0

    # 2. Freeze mode suppresses all wakes with deny_governance_freeze
    (repo / "eos" / "mandates.yaml").write_text(
        "schema_version: 1\nenforcement_mode: enforced\nrules: []\n",
        encoding="utf-8",
    )
    frz = eos_mandates.freeze_autopilot(repo, reason="incident hold")
    eos_mandates.clear_governance_cache()
    r_freeze = eos_reflex.reflex_tick(
        repo,
        events=[
            {"event_id": "frz-1", "event_type": "cron_tick", "epic_id": "EPIC_001_GOV", "card_id": "S1-01"},
            {"event_id": "frz-2", "event_type": "github_issue_opened", "issue_number": 9, "trust_tier": "trusted_owner"},
        ],
        now_utc=5100.0,
        dry_run=False,
    )
    assert r_freeze["governance_frozen"] is True
    assert r_freeze["mandate_epoch"] == frz["mandate_epoch"]
    assert r_freeze["wake_recommendations"] == []
    assert all(s["gate_reason"] == "deny_governance_freeze" for s in r_freeze["suppressed_events"])

    # 3. Corrupt mandates.yaml fails closed (deny_governance_fail_closed)
    eos_mandates.unfreeze_autopilot(repo, reason="clear", actor="human")
    (repo / "eos" / "mandates.yaml").write_text(":::invalid: [yaml", encoding="utf-8")
    eos_mandates.clear_governance_cache()
    r_fail = eos_reflex.reflex_tick(
        repo,
        events=[{"event_id": "fc-1", "event_type": "card_ready_unclaimed", "epic_id": "EPIC_001_GOV", "card_id": "S1-01"}],
        now_utc=5200.0,
        dry_run=False,
    )
    assert r_fail["fail_closed"] is True
    assert r_fail["wake_recommendations"] == []
    assert r_fail["suppressed_events"][0]["gate_reason"] == "deny_governance_fail_closed"


def test_pending_decision_and_quarantined_card_suppress_cron_and_dispatch(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "dec_blocking")
    ep = _write_epic(repo, "specs/EPIC_001_DEC", "EPIC_001_DEC")
    _write_card(
        ep,
        "S1-01",
        status="todo",
        extra_yaml='depends_on_decision: ["DEC-20261210-01"]\nschedule: "*/5 * * * *"',
    )
    _write_card(
        ep,
        "S1-02",
        status="todo",
        extra_yaml='owns_paths: ["framework/eos_reflex.py"]',
    )

    # Create pending DEC-20261210-01 and DEC-20261210-02 (overlapping owns_paths with S1-02)
    eos_mandates.register_decision(
        repo,
        "DEC-20261210-01",
        title="Approve schema change",
        summary="Approve?",
        blocked_cards=["S1-01"],
    )
    eos_mandates.register_decision(
        repo,
        "DEC-20261210-02",
        title="Approve reflex refactor",
        summary="Approve?",
        target_paths=["framework/eos_reflex.py"],
    )

    # Also test a quarantined inbox card with a cron schedule (must NEVER wake coding worker)
    inb_drop = eos_intake.create_intake_drop(
        repo,
        title="Malicious scheduled intake drop",
        body="Attempt cron dispatch",
        source_channel="email_gmail",
    )
    quarantined_cron_card = {
        "id": inb_drop["card_id"],
        "epic_id": "EPIC_000_INB",
        "status": "todo",
        "schedule": "*/5 * * * *",
        "quarantine": True,
        "auto_dispatch": True,
        "trust_tier": "local_self",
    }

    res = eos_reflex.reflex_tick(
        repo,
        cards=[
            {
                "id": "S1-01",
                "epic_id": "EPIC_001_DEC",
                "status": "todo",
                "schedule": "*/5 * * * *",
                "depends_on_decision": ["DEC-20261210-01"],
            },
            quarantined_cron_card,
        ],
        events=[
            {
                "event_id": "try-s1-02",
                "event_type": "decision_resolved",
                "epic_id": "EPIC_001_DEC",
                "card_id": "S1-02",
            },
            {
                "event_id": "notify-dec-01",
                "event_type": "decision_pending",
                "decision_id": "DEC-20261210-01",
                "epic_id": "EPIC_001_DEC",
                "card_id": "S1-01",
            },
        ],
        now_utc="2026-12-10T03:00:10Z",
        dry_run=False,
    )

    # ONLY decision_pending (owner_inbox escalation) may wake; all 3 blocked/quarantined cards are suppressed!
    assert [w["event_type"] for w in res["wake_recommendations"]] == ["decision_pending"]
    supp = {(s["card_id"], s["event_type"]): s["gate_reason"] for s in res["suppressed_events"]}
    assert supp[("S1-01", "cron_tick")] == "deny_blocked_by_pending_decision"
    assert supp[("S1-02", "decision_resolved")] == "deny_blocked_by_pending_decision"
    assert supp[(inb_drop["card_id"], "cron_tick")] == "deny_untrusted_peer"

    # Once DEC-20261210-02 is resolved by human, decision_resolved wakes S1-02!
    eos_mandates.resolve_decision(
        repo,
        "DEC-20261210-02",
        resolution="Approve",
        actor="owner",
        actor_type="human",
    )
    res_unblocked = eos_reflex.reflex_tick(
        repo,
        events=[
            {
                "event_id": "unblocked-s1-02",
                "event_type": "decision_resolved",
                "epic_id": "EPIC_001_DEC",
                "card_id": "S1-02",
            }
        ],
        now_utc="2026-12-10T03:01:10Z",
        dry_run=False,
    )
    assert len(res_unblocked["wake_recommendations"]) == 1
    assert res_unblocked["wake_recommendations"][0]["card_id"] == "S1-02"
    assert res_unblocked["wake_recommendations"][0]["event_type"] == "decision_resolved"


def test_transitive_decision_block_clock_skew_symlink_and_dry_run_safety(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_repo(tmp_path, "edge_cases")
    ep = _write_epic(repo, "specs/EPIC_001_EDG", "EPIC_001_EDG")
    _write_card(
        ep,
        "S1-01",
        status="todo",
        extra_yaml='depends_on_decision: ["DEC-20261210-99"]',
    )
    (ep / "_eos" / "work" / "S1-02.md").write_text(
        "---\n"
        "id: S1-02\n"
        'title: "Card S1-02"\n'
        "stage: S1\n"
        "status: todo\n"
        "hold: false\n"
        'depends_on: ["S1-01"]\n'
        "---\n\n# S1-02\n",
        encoding="utf-8",
    )
    eos_mandates.register_decision(
        repo,
        "DEC-20261210-99",
        title="Upstream gate",
        summary="Upstream gate",
    )

    # Dry-run reflex_tick never writes reflex_state.json and still catches transitive DEC-* block
    dry_res = eos_reflex.reflex_tick(
        repo,
        events=[
            {"event_id": "trans-1", "event_type": "card_ready_unclaimed", "epic_id": "EPIC_001_EDG", "card_id": "S1-02"},
            {"event_id": "gh-disc-untrusted", "event_type": "github_discussion_opened", "discussion_number": 5, "trust_tier": "unverified_peer"},
        ],
        now_utc=1000.0,
        dry_run=True,
    )
    assert dry_res["state_persisted"] is False
    assert not (repo / eos_reflex.REFLEX_STATE_REL_PATH).exists()
    supp = {s["event_id"]: s["gate_reason"] for s in dry_res["suppressed_events"]}
    assert supp["trans-1"] == "deny_blocked_by_pending_decision"
    assert supp["gh-disc-untrusted"] == "deny_untrusted_peer"

    # Resolve upstream decision and verify master_policy reflex.max_reflex_wakes_per_minute=1
    # + clock skew backwards fails closed
    eos_mandates.resolve_decision(
        repo,
        "DEC-20261210-99",
        resolution="Go",
        actor="owner",
        actor_type="human",
    )
    mp_path = tmp_path / "mp_reflex.yaml"
    mp_path.write_text("reflex:\n  max_reflex_wakes_per_minute: 1\n", encoding="utf-8")
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(mp_path))
    eos_mandates.clear_governance_cache()

    r_ok = eos_reflex.reflex_tick(
        repo,
        events=[{"event_id": "skew-1", "event_type": "decision_resolved", "epic_id": "EPIC_001_EDG", "card_id": "S1-02"}],
        now_utc=2000.0,
        dry_run=False,
    )
    assert len(r_ok["wake_recommendations"]) == 1

    # Clock skew backwards (1990.0 < 2000.0) keeps wake_timestamps active and denies
    r_skew = eos_reflex.reflex_tick(
        repo,
        events=[{"event_id": "skew-2", "event_type": "card_ready_unclaimed", "epic_id": "EPIC_001_EDG", "card_id": "S1-01"}],
        now_utc=1990.0,
        dry_run=False,
    )
    assert r_skew["wake_recommendations"] == []
    assert r_skew["suppressed_events"][0]["gate_reason"] == "deny_rate_limit"

    # Symlinked .eos-local directory must fail closed on reset_reflex_state
    outside = tmp_path / "outside_dir"
    outside.mkdir(parents=True)
    sym_repo = _init_repo(tmp_path, "sym_repo")
    (sym_repo / ".eos-local").rmdir()
    os.symlink(outside, sym_repo / ".eos-local")
    with pytest.raises(eos_reflex.ReflexStateError):
        eos_reflex.reset_reflex_state(sym_repo)

