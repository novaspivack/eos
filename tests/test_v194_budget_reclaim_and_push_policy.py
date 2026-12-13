"""Tests for EPIC_033_GOV/S1-03:

1. Per-Card Budget Breach -> Raise -> Reclaim lifecycle (solo & multi-user) + orchestrator watchdog.
2. 3-tier ``push_policy`` standard (``no_push``, ``push_on_release``, narrowed ``push_on_complete``),
   ``cns_remote_transport`` fail-closed enforcement, ``RL-10`` contradiction linter, and
   ``cns_guard`` advisory push warnings.
3. $0 Wake-on-Release (``card_freed`` / ``card_unblocked`` in ``.eos-board/events.jsonl``,
   ``epic.py wait-card``, and ``epic.py board watch --wake-on-release``) with zero unread
   coordinator directive pollution and privacy-safe metadata.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_guard  # noqa: E402
import cns_orchestrator  # noqa: E402
import cns_remote_transport as ert  # noqa: E402
import cns_rules_lint  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo_with_epic(
    tmp_path: Path,
    *,
    epic_id: str = "EPIC_001_TST",
    repo_cfg_extra: str = "",
    cards: tuple[dict[str, Any], ...] = (),
    private_epic: bool = False,
) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    _git(repo, "config", "user.name", "Test Owner")
    _git(repo, "config", "user.email", "owner@example.com")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        "schema_version: 1\nrepo_id: test-s103\n" + repo_cfg_extra,
        encoding="utf-8",
    )

    ep_root = (repo / ".eos-local" / "private" / epic_id) if private_epic else (repo / "specs" / epic_id)
    cns_dir = ep_root / "_eos"
    work_dir = cns_dir / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    vis_line = "visibility: private\nprivate: true\n" if private_epic else ""
    (cns_dir / "EPIC.md").write_text(
        f"---\nid: {epic_id}\ntitle: Test Epic\nstatus: active\nowner: owner\n{vis_line}"
        f"scope: S1-03 test epic\nsupersedes: []\nsuperseded_by: []\n"
        f"tracked_by:\n  - _eos/STATE.md\nopen_items: []\n---\n\n# Test Epic\n",
        encoding="utf-8",
    )
    (cns_dir / "STATE.md").write_text(
        "# STATE\n\n<!-- eos:auto:start -->\n<!-- eos:auto:end -->\n",
        encoding="utf-8",
    )
    (cns_dir / "DECISIONS.md").write_text("# DECISIONS\n", encoding="utf-8")

    for c in cards:
        cid = c["id"]
        stage = cid.split("-", 1)[0]
        title = c.get("title", f"Card {cid}")
        status = c.get("status", "todo")
        deps = json.dumps(c.get("depends_on", []))
        owns = c.get("owns_paths", [])
        owns_yaml = "owns_paths: []" if not owns else ("owns_paths:\n" + "\n".join(f"  - {p}" for p in owns))
        budget = c.get("budget")
        budget_yaml = ""
        if isinstance(budget, dict):
            b_lines = ["budget:"] + [f"  {bk}: {bv}" for bk, bv in budget.items()]
            budget_yaml = "\n".join(b_lines) + "\n"
        extra_lines = ""
        for k in ("tokens", "cost_usd", "created", "updated", "visibility"):
            if k in c:
                extra_lines += f"{k}: {c[k]}\n"
        if "created" not in c:
            extra_lines += "created: \"2026-12-10\"\n"
        if "updated" not in c:
            extra_lines += "updated: \"2026-12-10\"\n"
        (work_dir / f"{cid}.md").write_text(
            f"---\n"
            f"id: {cid}\n"
            f"title: {json.dumps(title)}\n"
            f"stage: {stage}\n"
            f"lane: core\n"
            f"gate: G1\n"
            f"status: {status}\n"
            f"owner: null\n"
            f"agent: null\n"
            f"depends_on: {deps}\n"
            f"decisions: []\n"
            f"spec: []\n"
            f"evidence: []\n"
            f"{owns_yaml}\n"
            f"{budget_yaml}"
            f"{extra_lines}"
            f"---\n\n"
            f"## Scope\nTest scope for {cid}.\n\n"
            f"## Acceptance\n- Verify {cid}.\n\n"
            f"## Key facts\n\n"
            f"## History\n",
            encoding="utf-8",
        )

    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml")
    if not private_epic:
        _git(repo, "add", "specs")
    _git(repo, "commit", "-q", "-m", "initial fixture")
    return repo, ep_root


# ---------------------------------------------------------------------------
# 1. Per-Card Budget Breach -> Raise -> Reclaim (IDE-33) + Watchdog
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("multi_user", [False, True])
def test_budget_breach_raise_keeps_escalation_open_until_reclaim_resolves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, multi_user: bool
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "nonexistent_settings.json"))
    extra_cfg = ""
    if multi_user:
        extra_cfg = (
            "team:\n"
            "  mode: multi_user\n"
            "  leader: owner\n"
            "  members:\n"
            "    - handle: owner\n"
            "      uid: uid-owner\n"
            "      role: leader\n"
            "      email: owner@example.com\n"
        )
    repo, ep_root = _init_repo_with_epic(
        tmp_path,
        repo_cfg_extra=extra_cfg,
        cards=(
            {
                "id": "S1-01",
                "tokens": 250,
                "budget": {"max_tokens": 100, "on_exceed": "pause_and_escalate"},
            },
        ),
    )
    ep = epic_mod.load_epic(ep_root)
    if multi_user:
        epic_mod.approve_card(ep, "S1-01")

    # 1. Initial claim fails on budget breach and opens deduplicated [Budget Escalation]
    with pytest.raises(cns_device.CardBudgetExceededError):
        epic_mod.claim_card(ep, "S1-01", agent="worker-1", note="attempt 1")
    with pytest.raises(cns_device.CardBudgetExceededError):
        epic_mod.claim_card(ep, "S1-01", agent="worker-2", note="attempt 2")

    inbox_after_breach = epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
    budget_items = [
        e for e in inbox_after_breach
        if e.get("card") == "S1-01" and "[Budget Escalation]" in str(e.get("message") or "")
    ]
    assert len(budget_items) == 1
    assert budget_items[0]["status"] == "pending"
    if multi_user:
        assert (cns_config.resolve_repo_state_dir(repo, ".cns-local") / "owner_inbox.md").is_file()

    # 2. Raise the card's budget -> [Budget Escalation] remains visibly open until re-claimed
    card_path = ep.work / "S1-01.md"
    card_txt = card_path.read_text(encoding="utf-8")
    card_path.write_text(card_txt.replace("max_tokens: 100", "max_tokens: 1000"), encoding="utf-8")
    if multi_user:
        epic_mod.approve_card(ep, "S1-01")

    still_open = [
        e for e in epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
        if e.get("card") == "S1-01" and "[Budget Escalation]" in str(e.get("message") or "")
    ]
    assert len(still_open) == 1
    assert still_open[0]["status"] == "pending"

    # 3. Clean re-claim succeeds (not blocked by [Budget Escalation] in solo or multi_user)
    #    and auto-resolves the [Budget Escalation] Owner Inbox entry.
    claimed_path = epic_mod.claim_card(ep, "S1-01", agent="worker-1", note="reclaim after budget raise")
    assert claimed_path == card_path
    assert epic_mod.parse_card(card_path).status == "in_progress"

    after_reclaim = [
        e for e in epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
        if e.get("card") == "S1-01" and "[Budget Escalation]" in str(e.get("message") or "")
    ]
    assert len(after_reclaim) == 1
    assert after_reclaim[0]["status"] == "acked"
    assert after_reclaim[0]["acked_by"] == "worker-1"
    assert "Auto-resolved" in str(after_reclaim[0].get("ack_note") or "")


def test_multi_user_non_budget_approved_directive_still_blocks_and_pause_preserves_escalation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "nonexistent_settings.json"))
    repo, ep_root = _init_repo_with_epic(
        tmp_path,
        repo_cfg_extra=(
            "team:\n"
            "  mode: multi_user\n"
            "  leader: owner\n"
            "  members:\n"
            "    - handle: owner\n"
            "      uid: uid-owner\n"
            "      role: leader\n"
            "      email: owner@example.com\n"
        ),
        cards=(
            {
                "id": "S1-01",
                "tokens": 250,
                "budget": {"max_tokens": 100, "on_exceed": "pause_and_escalate"},
            },
            {"id": "S1-02"},
        ),
    )
    ep = epic_mod.load_epic(ep_root)
    epic_mod.approve_card(ep, "S1-01")
    epic_mod.approve_card(ep, "S1-02")

    with pytest.raises(cns_device.CardBudgetExceededError):
        epic_mod.claim_card(ep, "S1-01", agent="worker-1", note="breach")

    # Raise budget, then pause board -> claim fails, [Budget Escalation] stays pending
    cp = ep.work / "S1-01.md"
    cp.write_text(cp.read_text(encoding="utf-8").replace("max_tokens: 100", "max_tokens: 500"), encoding="utf-8")
    epic_mod.approve_card(ep, "S1-01")
    cns_board.pause_board(repo, message="hold all claims", by="owner")
    with pytest.raises(epic_mod.CnsError):
        epic_mod.claim_card(ep, "S1-01", agent="worker-1", note="while paused")
    esc_now = [
        e for e in epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
        if e.get("card") == "S1-01" and "[Budget Escalation]" in str(e.get("message") or "")
    ]
    assert esc_now[0]["status"] == "pending"

    # Unrelated approved card directive still blocks claim_card on S1-02
    cns_board.resume_board(repo, by="owner")
    epic_mod.append_owner_inbox(ep, message="Wait for schema signoff", kind="directive", card_id="S1-02", author="owner")
    with pytest.raises(epic_mod.QueuePrecedenceError):
        epic_mod.claim_card(ep, "S1-02", agent="worker-1", note="should block")


def test_orchestrator_tick_unclaimed_watchdog_raised_budget_and_newly_unblocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "nonexistent_settings.json"))
    # Anchor now_utc +2h ahead of real wall-clock so escalate_card_budget_breach() (stamped at real now)
    # is always >30m old regardless of when the test suite runs.
    now_utc = datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(hours=2)
    stale_et = (now_utc - timedelta(minutes=90)).astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M")
    fresh_et = (now_utc - timedelta(minutes=5)).astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M")

    repo, ep_root = _init_repo_with_epic(
        tmp_path,
        repo_cfg_extra=(
            "orchestrator:\n"
            "  enabled: true\n"
            "  unclaimed_watchdog_minutes: 30\n"
        ),
        cards=(
            {
                "id": "S1-01",
                "status": "done",
                "updated": stale_et,
            },
            {
                "id": "S1-02",
                "status": "todo",
                "depends_on": ["S1-01"],
                "updated": stale_et,
            },
            {
                "id": "S1-03",
                "status": "todo",
                "tokens": 200,
                "budget": {"max_tokens": 500, "on_exceed": "pause_and_escalate"},
                "updated": stale_et,
            },
            {
                "id": "S1-04",
                "status": "todo",
                "depends_on": ["S1-01"],
                "updated": fresh_et,
            },
        ),
    )
    ep = epic_mod.load_epic(ep_root)
    # Record a pending [Budget Escalation] on S1-03 (simulating prior breach + budget raise to 500)
    epic_mod.escalate_card_budget_breach(
        repo,
        ep,
        "S1-03",
        {"exceeded_reasons": ["tokens 200 >= 100"]},
        actor="eos-budget-guard",
    )
    # Emit a fresh card_unblocked event 5m ago for S1-04 and a stale one 90m ago for S1-02
    cns_board.emit_card_event(
        repo,
        event="card_unblocked",
        epic=ep.name,
        card_id="S1-02",
        status="todo",
        trigger_card_id="S1-01",
        source="release",
    )
    # Backdate S1-02's event to 90m ago and add S1-04's event 5m ago
    ev_path = cns_board._events_path(cns_board.board_dir(repo))
    rows = [json.loads(ln) for ln in ev_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    rows[0]["ts"] = (now_utc - timedelta(minutes=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows.append(
        {
            "id": "EVT-fresh-s104",
            "seq": 2,
            "ts": (now_utc - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event": "card_unblocked",
            "epic": ep.name,
            "card_id": "S1-04",
            "status": "todo",
            "claim_epoch": 0,
            "trigger_card_id": "S1-01",
            "source": "release",
            "private": False,
        }
    )
    ev_path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    # 1. Autopilot is OFF -> S1-02 (newly_unblocked_unclaimed) and S1-03 (raised_budget_unclaimed) fire;
    #    S1-04 (5m < 30m) does NOT fire.
    tick = cns_orchestrator.orchestrator_tick(repo, apply=True, now=now_utc)
    alerts = tick["signals"]["unclaimed_watchdog_alerts"]
    by_cid = {a["card_id"]: a for a in alerts}
    assert tick["signals"]["unclaimed_watchdog_alerts_count"] == 2
    assert by_cid["S1-02"]["reason"] == "newly_unblocked_unclaimed"
    assert by_cid["S1-03"]["reason"] == "raised_budget_unclaimed"
    assert "S1-04" not in by_cid
    assert any(act["action"] == "unclaimed_card_watchdog" for act in tick["actions"])

    # 2. Autopilot ON -> watchdog suppresses unclaimed alerts
    cfg_p = repo / "eos" / "cns_repo_config.yaml"
    cfg_p.write_text(cfg_p.read_text(encoding="utf-8") + "autopilot:\n  enabled: true\n", encoding="utf-8")
    tick_ap = cns_orchestrator.orchestrator_tick(repo, apply=False, now=now_utc)
    assert tick_ap["signals"]["unclaimed_watchdog_alerts_count"] == 0


# ---------------------------------------------------------------------------
# 1b. Unclaimed watchdog ``Acked At`` anchor (v1.10.1)
# ---------------------------------------------------------------------------

_ACKED_AT_LINE_RE = re.compile(r"(\*\*Acked At:\*\*\s*)(.+)")


def _anchor_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    anchor_line: str = "",
    minutes_line: str = "  unclaimed_watchdog_minutes: 30\n",
    multi_user: bool = False,
    card_updated: str | None = None,
    now_utc: datetime | None = None,
) -> tuple[Path, Any, datetime]:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "nonexistent_settings.json"))
    now = now_utc or (datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(hours=2))
    upd = card_updated or _et_minutes_ago(now, 600)
    extra = "orchestrator:\n  enabled: true\n" + minutes_line + anchor_line
    if multi_user:
        extra += (
            "team:\n  mode: multi_user\n  leader: owner\n  members:\n"
            "    - handle: owner\n      uid: uid-owner\n      role: leader\n"
            "      email: owner@example.com\n"
        )
    repo, ep_root = _init_repo_with_epic(
        tmp_path,
        repo_cfg_extra=extra,
        cards=(
            {
                "id": "S1-03",
                "status": "todo",
                "tokens": 200,
                "budget": {"max_tokens": 500, "on_exceed": "pause_and_escalate"},
                "updated": upd,
            },
        ),
    )
    ep = epic_mod.load_epic(ep_root)
    if multi_user:
        epic_mod.approve_card(ep, "S1-03")
    return repo, ep, now


def _et_minutes_ago(now: datetime, minutes: float) -> str:
    return (now - timedelta(minutes=minutes)).astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M")


def _escalate_and_ack(
    repo: Path,
    ep: Any,
    *,
    acked_minutes_ago: float | None,
    now: datetime,
    note: str = "raised budget to 500",
    by: str = "owner",
) -> str:
    """Open a [Budget Escalation] for S1-03; optionally ack it with a controlled ``Acked At``."""
    item = epic_mod.escalate_card_budget_breach(
        repo, ep, "S1-03", {"exceeded_reasons": ["tokens 200 >= 100"]}, actor="eos-budget-guard"
    )
    assert item is not None
    entry_id = str(item["id"])
    if acked_minutes_ago is not None:
        epic_mod.ack_owner_inbox(ep, entry_id, by=by, note=note)
        _set_acked_at(repo, ep, now - timedelta(minutes=acked_minutes_ago))
    return entry_id


def _set_acked_at(repo: Path, ep: Any, when: datetime) -> None:
    stamp = when.astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M ET")
    hit = False
    for path in (
        epic_mod.owner_inbox_path(ep),
        cns_config.resolve_repo_state_dir(repo, ".cns-local") / "owner_inbox.md",
    ):
        if not path.is_file():
            continue
        txt = path.read_text(encoding="utf-8")
        new_txt, n = _ACKED_AT_LINE_RE.subn(lambda m: m.group(1) + stamp, txt)
        if n:
            path.write_text(new_txt, encoding="utf-8")
            hit = True
    assert hit, "no Acked At line found to rewrite"


def _backdate_escalation_created(repo: Path, ep: Any, now: datetime, minutes_ago: float) -> None:
    stamp = (now - timedelta(minutes=minutes_ago)).astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M ET")
    for path in (
        epic_mod.owner_inbox_path(ep),
        cns_config.resolve_repo_state_dir(repo, ".cns-local") / "owner_inbox.md",
    ):
        if path.is_file():
            txt = path.read_text(encoding="utf-8")
            path.write_text(re.sub(r"(\*\*Created:\*\*\s*)(.+)", lambda m: m.group(1) + stamp, txt), encoding="utf-8")


def _raised_alerts(repo: Path, now: datetime) -> list[dict[str, Any]]:
    tick = cns_orchestrator.orchestrator_tick(repo, apply=False, now=now)
    return [a for a in tick["signals"]["unclaimed_watchdog_alerts"] if a["reason"] == "raised_budget_unclaimed"]


def _patch_card(ep: Any, card_id: str, old: str, new: str) -> None:
    cp = ep.work / f"{card_id}.md"
    txt = cp.read_text(encoding="utf-8")
    assert old in txt
    cp.write_text(txt.replace(old, new, 1), encoding="utf-8")


@pytest.mark.parametrize("multi_user", [False, True])
def test_acked_budget_escalation_starts_clock_at_acked_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, multi_user: bool
) -> None:
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch, multi_user=multi_user)
    _escalate_and_ack(repo, ep, acked_minutes_ago=45, now=now)
    alerts = _raised_alerts(repo, now)
    assert len(alerts) == 1
    a = alerts[0]
    assert a["card_id"] == "S1-03"
    assert a["anchor"] == "acked_at"
    assert a["idle_minutes"] == pytest.approx(45.0, abs=1.0)
    assert a["since"] == (now - timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M:00Z")
    if multi_user:
        assert (cns_config.resolve_repo_state_dir(repo, ".cns-local") / "owner_inbox.md").is_file()


def test_acked_clock_below_threshold_does_not_fire_and_uses_ack_not_creation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch)
    # Escalation created long ago, acked only 10 minutes ago: clock runs from the ack.
    _escalate_and_ack(repo, ep, acked_minutes_ago=10, now=now)
    _backdate_escalation_created(repo, ep, now, 300)
    assert _raised_alerts(repo, now) == []
    # 25 minutes later (35m since ack) it fires.
    later = now + timedelta(minutes=25)
    alerts = _raised_alerts(repo, later)
    assert len(alerts) == 1 and alerts[0]["idle_minutes"] == pytest.approx(35.0, abs=1.0)


def test_later_card_update_wins_over_acked_at(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0) + timedelta(hours=2)
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch, card_updated=_et_minutes_ago(now, 10), now_utc=now)
    _escalate_and_ack(repo, ep, acked_minutes_ago=60, now=now)
    assert _raised_alerts(repo, now) == []  # max(updated=10m ago, acked=60m ago) -> 10m idle
    alerts = _raised_alerts(repo, now + timedelta(minutes=30))
    assert len(alerts) == 1 and alerts[0]["idle_minutes"] == pytest.approx(40.0, abs=1.0)


def test_pending_escalation_still_anchors_on_creation_in_both_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for sub, anchor_line in (("a", ""), ("b", "  unclaimed_watchdog_anchor: escalation\n")):
        d = tmp_path / sub
        d.mkdir()
        repo, ep, now = _anchor_repo(d, monkeypatch, anchor_line=anchor_line)
        _escalate_and_ack(repo, ep, acked_minutes_ago=None, now=now)
        alerts = _raised_alerts(repo, now)
        assert len(alerts) == 1 and alerts[0]["anchor"] == "escalation_created"


def test_escalation_anchor_mode_ignores_acked_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch, anchor_line="  unclaimed_watchdog_anchor: escalation\n")
    _escalate_and_ack(repo, ep, acked_minutes_ago=90, now=now)
    assert _raised_alerts(repo, now) == []
    cfg = cns_config.load_orchestrator_config(epic_mod._effective_repo_config(repo))
    assert cfg["unclaimed_watchdog_anchor"] == "escalation"


def test_anchor_config_default_nested_and_validation() -> None:
    assert cns_config.load_orchestrator_config({})["unclaimed_watchdog_anchor"] == "ack"
    assert cns_config.load_orchestrator_config({"orchestrator": {"unclaimed_watchdog_anchor": " Escalation "}})[
        "unclaimed_watchdog_anchor"
    ] == "escalation"
    assert cns_config.load_orchestrator_config(
        {"orchestrator": {"unclaimed_watchdog": {"enabled": True, "anchor": "escalation"}}}
    )["unclaimed_watchdog_anchor"] == "escalation"
    assert cns_config.load_orchestrator_config({"orchestrator": {"unclaimed_watchdog_anchor": "bogus"}})[
        "unclaimed_watchdog_anchor"
    ] == "ack"
    assert cns_config.validate_orchestrator_config({"orchestrator": {"unclaimed_watchdog_anchor": "ack"}}) == []
    errs = cns_config.validate_orchestrator_config({"orchestrator": {"unclaimed_watchdog_anchor": "bogus"}})
    assert any("unclaimed_watchdog_anchor" in e for e in errs)
    errs = cns_config.validate_orchestrator_config(
        {"orchestrator": {"unclaimed_watchdog": {"anchor": "nope"}}}
    )
    assert any("unclaimed_watchdog.anchor" in e for e in errs)


def test_claim_auto_resolved_ack_is_not_an_owner_ack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch)
    _escalate_and_ack(
        repo, ep, acked_minutes_ago=90, now=now, note="Auto-resolved on card re-claim", by="worker-1"
    )
    assert _raised_alerts(repo, now) == []


def test_watch_stops_after_claim_release_close_or_reblock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch)
    _escalate_and_ack(repo, ep, acked_minutes_ago=90, now=now)
    assert len(_raised_alerts(repo, now)) == 1

    # (a) currently claimed -> stop
    _patch_card(ep, "S1-03", "agent: null", "agent: worker-1")
    assert _raised_alerts(repo, now) == []
    _patch_card(ep, "S1-03", "agent: worker-1", "agent: null")
    assert len(_raised_alerts(repo, now)) == 1

    # (b) claimed after the ack, then released (stamp left behind) -> stop
    _patch_card(ep, "S1-03", "status: todo\n", f"status: todo\nstarted: \"{_et_minutes_ago(now, 60)}\"\n")
    assert _raised_alerts(repo, now) == []
    _patch_card(ep, "S1-03", f"started: \"{_et_minutes_ago(now, 60)}\"\n", "")
    assert len(_raised_alerts(repo, now)) == 1

    # (c) claim stamp older than the ack does not count as a claim since the ack
    _patch_card(ep, "S1-03", "status: todo\n", f"status: todo\nstarted: \"{_et_minutes_ago(now, 300)}\"\n")
    assert len(_raised_alerts(repo, now)) == 1
    _patch_card(ep, "S1-03", f"started: \"{_et_minutes_ago(now, 300)}\"\n", "")

    # (d) claim released after the ack leaves a card_freed event -> stop
    cns_board.emit_card_event(repo, event="card_freed", epic=ep.name, card_id="S1-03", status="todo", claim_epoch=1)
    ev_path = cns_board._events_path(cns_board.board_dir(repo))
    rows = [json.loads(ln) for ln in ev_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    rows[-1]["ts"] = (now - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ev_path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert _raised_alerts(repo, now) == []
    rows[-1]["ts"] = (now - timedelta(minutes=200)).strftime("%Y-%m-%dT%H:%M:%SZ")  # before the ack
    ev_path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert len(_raised_alerts(repo, now)) == 1

    # (e) budget exceeded again -> blocked, no unclaimed alert
    _patch_card(ep, "S1-03", "tokens: 200", "tokens: 900")
    assert _raised_alerts(repo, now) == []
    _patch_card(ep, "S1-03", "tokens: 900", "tokens: 200")
    assert len(_raised_alerts(repo, now)) == 1

    # (f) a fresh pending escalation (re-block) takes over the anchor from the old ack
    _escalate_and_ack(repo, ep, acked_minutes_ago=None, now=now)
    fresh = _raised_alerts(repo, now)
    assert len(fresh) == 1 and fresh[0]["anchor"] == "escalation_created"
    epic_mod.ack_owner_inbox(ep, str(epic_mod.load_effective_owner_inbox(ep)[-1]["id"]), by="owner", note="ok")

    # (g) closed card -> stop
    _patch_card(ep, "S1-03", "status: todo", "status: done")
    assert _raised_alerts(repo, now) == []


def test_acked_watchdog_respects_autopilot_and_zero_tax_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch)
    _escalate_and_ack(repo, ep, acked_minutes_ago=90, now=now)
    assert len(_raised_alerts(repo, now)) == 1
    cfg_p = repo / "eos" / "cns_repo_config.yaml"
    original = cfg_p.read_text(encoding="utf-8")
    cfg_p.write_text(original + "autopilot:\n  enabled: true\n", encoding="utf-8")
    assert _raised_alerts(repo, now) == []
    cfg_p.write_text(original.replace("  unclaimed_watchdog_minutes: 30\n", ""), encoding="utf-8")
    tick = cns_orchestrator.orchestrator_tick(repo, apply=False, now=now)
    assert tick["signals"]["unclaimed_watchdog_alerts_count"] == 0


# ---------------------------------------------------------------------------
# 2. No Auto-Push Policy Standard (IDE-34) + RL-10 + cns_guard
# ---------------------------------------------------------------------------


def test_push_policy_three_tier_config_and_remote_transport_fail_closed(tmp_path: Path) -> None:
    assert cns_config.VALID_PUSH_POLICIES == ("no_push", "push_on_release", "push_on_complete")
    assert cns_config.DEFAULT_PUSH_POLICY == "no_push"
    assert cns_config.resolve_push_policy({}) == "no_push"
    assert cns_config.resolve_push_policy({"push_policy": "push_on_release"}) == "push_on_release"
    assert cns_config.resolve_push_policy(
        {"push_policy": "push_on_complete"},
        master_policy={"push_policy": "push_on_release"},
    ) == "push_on_release"

    assert cns_config.validate_push_policy_config({"push_policy": "no_push"}) == []
    assert cns_config.validate_push_policy_config({"push_policy": "push_on_release"}) == []
    assert cns_config.validate_push_policy_config({"push_policy": "push_on_complete"}) == []
    assert cns_config.validate_push_policy_config({"push_policy": "yolo_push"}) != []

    assert cns_config.push_policy_allows_autonomous_push("no_push") is False
    assert cns_config.push_policy_allows_autonomous_push("push_on_release") is False
    assert cns_config.push_policy_allows_autonomous_push("push_on_complete", actor_role="worker", at_exit_gate=True) is False
    assert cns_config.push_policy_allows_autonomous_push("push_on_complete", actor_role="orchestrator", at_exit_gate=False) is False
    assert cns_config.push_policy_allows_autonomous_push("push_on_complete", actor_role="orchestrator", at_exit_gate=True) is True

    # cns_remote_transport.evaluate_auto_pr_gate preserves 8-arg legacy compatibility and enforces 3-tier push_policy
    assert ert.evaluate_auto_pr_gate(True, True, True, True, True, True, True, True) == "allow_draft_pr"
    assert ert.evaluate_auto_pr_gate(
        True, True, True, True, True, True, True, True, push_policy="push_on_release"
    ) == "deny_push_policy_no_push"
    assert ert.evaluate_auto_pr_gate(
        True, True, True, True, True, True, True, True, push_policy="no_push"
    ) == "deny_push_policy_no_push"
    assert ert.evaluate_auto_pr_gate(
        True, True, True, True, True, True, True, True,
        push_policy="push_on_complete", actor_role="worker", at_exit_gate=True,
    ) == "deny_push_policy_no_push"
    assert ert.evaluate_auto_pr_gate(
        True, True, True, True, True, True, True, True,
        push_policy="push_on_complete", actor_role="orchestrator", at_exit_gate=False,
    ) == "deny_push_policy_no_push"
    assert ert.evaluate_auto_pr_gate(
        True, True, True, True, True, True, True, True,
        push_policy="push_on_complete", actor_role="orchestrator", at_exit_gate=True,
    ) == "allow_draft_pr"

    # push_autopilot_branch & open_autopilot_pr fail closed on push_on_release and leaf/mid-wave push_on_complete
    repo, _ = _init_repo_with_epic(tmp_path)
    _git(repo, "checkout", "-b", "eos/autopilot/test-branch")
    (repo / "src.txt").write_text("clean\n", encoding="utf-8")
    _git(repo, "add", "src.txt")
    _git(repo, "commit", "-q", "-m", "branch commit")

    for bad_kwargs in (
        {"push_policy": "push_on_release"},
        {"push_policy": "no_push"},
        {"push_policy": "push_on_complete", "actor_role": "worker", "at_exit_gate": True},
        {"push_policy": "push_on_complete", "actor_role": "orchestrator", "at_exit_gate": False},
    ):
        with pytest.raises(ert.RemoteTransportPushError) as exc:
            ert.push_autopilot_branch(
                repo,
                branch="eos/autopilot/test-branch",
                auto_pr_enabled=True,
                verify_passed=True,
                verifier_passed=True,
                dry_run=True,
                **bad_kwargs,
            )
        assert exc.value.code == "push_policy_denied"

    ok_dry = ert.push_autopilot_branch(
        repo,
        branch="eos/autopilot/test-branch",
        push_policy="push_on_complete",
        actor_role="orchestrator",
        at_exit_gate=True,
        auto_pr_enabled=True,
        verify_passed=True,
        verifier_passed=True,
        dry_run=True,
    )
    assert ok_dry["ok"] is True

    with pytest.raises(ert.RemoteTransportPushError) as pr_exc:
        ert.open_autopilot_pr(
            repo,
            owner_repo="swarmcns/swarmcns",
            branch="eos/autopilot/test-branch",
            base_branch="main",
            title="Test",
            body="Body",
            card_uid="EPIC_001_TST/S1-01",
            push_policy="push_on_release",
            dry_run=True,
        )
    assert pr_exc.value.code == "push_policy_denied"


def test_rl10_detects_auto_push_contradictions_without_doc_false_positives(tmp_path: Path) -> None:
    repo, _ = _init_repo_with_epic(tmp_path, repo_cfg_extra="push_policy: push_on_release\n")
    (repo / "eos" / "epic.py").write_text("# stub\n", encoding="utf-8")

    # 1. Valid-pass prose explaining push_policy & prohibitive rules -> zero RL-10 findings
    (repo / "AGENTS.md").write_text(
        "# Repo Rules\n\n"
        "Follow `eos/CNS_AGENT_RULES.md`.\n"
        "- Under `push_policy: push_on_release`, create local commits and never auto-push.\n"
        "- Replaces the old \"push after every verified unit\" default.\n"
        "- `push_policy: push_on_complete` restricts pushes to an orchestrator at exit gate.\n"
        "- Example anti-pattern: auto-push every verified unit.\n"
        "\n```markdown\nAuto-push every verified unit to origin/main.\n```\n",
        encoding="utf-8",
    )
    clean_rep = cns_rules_lint.lint_repo_rules(repo)
    assert clean_rep["strict_ok"] is True
    assert not any(f["code"] == "RL-10" for f in clean_rep["findings"])

    # 2. Positive detection: repo rule directing auto-push under push_on_release / no_push
    (repo / "AGENTS.md").write_text(
        "# Bad Rules\n\n"
        "Follow `eos/CNS_AGENT_RULES.md`.\n"
        "- Auto-push every verified unit to origin/main.\n"
        "- Always run `git push origin main` after tests pass.\n",
        encoding="utf-8",
    )
    bad_rep = cns_rules_lint.lint_repo_rules(repo)
    rl10_findings = [f for f in bad_rep["findings"] if f["code"] == "RL-10"]
    assert len(rl10_findings) == 2
    assert all(f["layer"] == "L3_repo_contract" for f in rl10_findings)
    assert bad_rep["strict_ok"] is False

    # 3. Positive detection on global rule file (L4_personal)
    fake_home = tmp_path / "home"
    (fake_home / ".claude").mkdir(parents=True)
    (fake_home / ".claude" / "CLAUDE.md").write_text(
        "# Global\n- Commit and push after every verified change.\n",
        encoding="utf-8",
    )
    (repo / "AGENTS.md").write_text("Follow `eos/CNS_AGENT_RULES.md`.\n", encoding="utf-8")
    glob_rep = cns_rules_lint.lint_repo_rules(repo, include_global=True, global_home=fake_home)
    glob_rl10 = [f for f in glob_rep["findings"] if f["code"] == "RL-10"]
    assert len(glob_rl10) == 1
    assert glob_rl10[0]["layer"] == "L4_personal"

    # 4. Under push_policy: push_on_complete, RL-10 does not trigger on exit-gate rules
    txt_rep = cns_rules_lint.lint_rule_text(
        "- Orchestrator pushes at epic exit gate.\n",
        push_policy="push_on_complete",
    )
    assert not any(f["code"] == "RL-10" for f in txt_rep["findings"])


def test_cns_guard_advisory_warning_on_git_push(tmp_path: Path) -> None:
    repo_no, _ = _init_repo_with_epic(tmp_path / "r_no", repo_cfg_extra="push_policy: no_push\n")
    res_no = cns_guard.check_command_safety(repo_no, "git push origin main")
    assert res_no["decision"] == "allow"
    assert res_no["allowed"] is True
    assert res_no["push_policy"] == "no_push"
    assert "push_policy_advisory" in res_no["matched_rules"]
    assert len(res_no["warnings"]) == 1
    assert any("push_policy='no_push'" in r for r in res_no["reasons"])

    repo_rel, _ = _init_repo_with_epic(tmp_path / "r_rel", repo_cfg_extra="push_policy: push_on_release\n")
    res_rel = cns_guard.check_command_safety(repo_rel, "git push origin feature/x")
    assert res_rel["decision"] == "allow"
    assert res_rel["push_policy"] == "push_on_release"
    assert "push_policy_advisory" in res_rel["matched_rules"]
    assert len(res_rel["warnings"]) == 1

    # Explicit human approval or push_on_complete suppresses autonomous-push advisory
    res_human = cns_guard.check_command_safety(repo_no, "git push origin main", explicit_human_approval=True)
    assert res_human["warnings"] == []
    assert "push_policy_advisory" not in res_human["matched_rules"]

    repo_comp, _ = _init_repo_with_epic(tmp_path / "r_comp", repo_cfg_extra="push_policy: push_on_complete\n")
    res_comp = cns_guard.check_command_safety(repo_comp, "git push origin main")
    assert res_comp["warnings"] == []
    assert "push_policy_advisory" not in res_comp["matched_rules"]


# ---------------------------------------------------------------------------
# 3. $0 Wake-on-Release (D-20261210-06)
# ---------------------------------------------------------------------------


def test_wake_on_release_events_privacy_and_zero_coordinator_unread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "nonexistent_settings.json"))
    repo, ep_root = _init_repo_with_epic(
        tmp_path,
        cards=(
            {"id": "S1-01", "title": "Secret Card Alpha Title", "owns_paths": ["src/secret_path.py"]},
            {"id": "S1-02", "title": "Downstream Card Beta", "depends_on": ["S1-01"], "owns_paths": ["src/beta.py"]},
        ),
    )
    ep = epic_mod.load_epic(ep_root)

    # 1. Claim S1-01, then release back to todo -> emits card_freed
    epic_mod.claim_card(ep, "S1-01", agent="w1", note="working")
    epic_mod.release_card(ep, "S1-01", status="todo", agent="w1", note="yielded")

    events = cns_board.read_board_events(repo)
    assert len(events) == 1
    ev1 = events[0]
    assert ev1["event"] == "card_freed"
    assert ev1["epic"] == "EPIC_001_TST"
    assert ev1["card_id"] == "S1-01"
    assert ev1["status"] == "todo"
    assert ev1["source"] == "release"
    # Privacy: never emit titles or owns_paths
    raw_ev1 = json.dumps(ev1)
    assert "Secret Card Alpha Title" not in raw_ev1
    assert "secret_path.py" not in raw_ev1
    assert set(ev1.keys()) <= {
        "id", "seq", "ts", "event", "epic", "card_id", "status",
        "claim_epoch", "trigger_card_id", "source", "private",
    }

    # 2. Claim S1-01 again, then force-reclaim -> emits card_freed (source="reclaim")
    epic_mod.claim_card(ep, "S1-01", agent="w2", note="reclaimed target")
    epic_mod.reclaim_card(ep, "S1-01", by_handle="coordinator", reason="stalled test", force=True)
    events = cns_board.read_board_events(repo)
    assert events[-1]["event"] == "card_freed"
    assert events[-1]["source"] == "reclaim"

    # 3. Complete S1-01 -> emits card_unblocked for downstream S1-02
    epic_mod.claim_card(ep, "S1-01", agent="w3", note="finish S1-01")
    epic_mod.release_card(ep, "S1-01", status="done", agent="w3", note="verified; pytest passed")
    events = cns_board.read_board_events(repo)
    assert events[-1]["event"] == "card_unblocked"
    assert events[-1]["card_id"] == "S1-02"
    assert events[-1]["trigger_card_id"] == "S1-01"
    assert events[-1]["source"] == "release"

    # 4. Private epic card release marks private=True and leaks ZERO titles/paths
    priv_repo, priv_ep_root = _init_repo_with_epic(
        tmp_path / "priv",
        epic_id="EPIC_999_SEC",
        private_epic=True,
        cards=(
            {"id": "S1-01", "title": "Confidential M&A Plan", "owns_paths": ["internal/private/ma.md"], "visibility": "private"},
            {"id": "S1-02", "title": "Followup", "depends_on": ["S1-01"], "visibility": "private"},
        ),
    )
    priv_ep = epic_mod.load_epic(priv_ep_root)
    epic_mod.claim_card(priv_ep, "S1-01", agent="w-priv", note="work")
    epic_mod.release_card(priv_ep, "S1-01", status="done", agent="w-priv", note="done; pytest passed")
    priv_evs = cns_board.read_board_events(priv_repo)
    assert priv_evs and priv_evs[-1]["private"] is True
    raw_priv = json.dumps(priv_evs)
    assert "Confidential M&A Plan" not in raw_priv
    assert "internal/private/ma.md" not in raw_priv

    # 5. Strictly separated from messages.jsonl: coordinator unread messages remain 0
    unread_for_coord = cns_board.read_messages(repo, for_agent="coordinator", unread_only=True)
    assert unread_for_coord == []


def test_wait_card_and_board_watch_wake_on_release_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(tmp_path / "global_eos"))
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(tmp_path / "nonexistent_settings.json"))
    repo, ep_root = _init_repo_with_epic(
        tmp_path,
        cards=(
            {"id": "S1-01"},
            {"id": "S1-02", "depends_on": ["S1-01"]},
        ),
    )
    ep = epic_mod.load_epic(ep_root)

    # 1. Immediately ready -> exit 0 (CARD_READY)
    rc_ready = epic_mod.main(["wait-card", "S1-01", "--epic", str(ep_root), "--timeout", "0.2", "--json"])
    assert rc_ready == 0
    assert json.loads(capsys.readouterr().out)["status"] == "CARD_READY"

    # 2. Claimed & timeout -> exit 1 (TIMEOUT)
    epic_mod.claim_card(ep, "S1-01", agent="w1", note="holding")
    rc_to = epic_mod.main(["wait-card", "S1-01", "--epic", str(ep_root), "--timeout", "0.08", "--poll-interval", "0.02", "--json"])
    assert rc_to == 1
    assert json.loads(capsys.readouterr().out)["status"] == "TIMEOUT"

    # 3. Async wake on release -> wait-card wakes immediately with exit 0 (CARD_FREED)
    def _release_soon() -> None:
        time.sleep(0.08)
        epic_mod.release_card(ep, "S1-01", status="todo", agent="w1", note="freed")

    t_rel = threading.Thread(target=_release_soon, daemon=True)
    t_rel.start()
    rc_wake = epic_mod.main(["wait-card", "S1-01", "--epic", str(ep_root), "--timeout", "3.0", "--poll-interval", "0.02", "--json"])
    t_rel.join(timeout=2.0)
    assert rc_wake == 0
    wake_out = json.loads(capsys.readouterr().out)
    assert wake_out["status"] in ("CARD_FREED", "CARD_READY")

    # 4. Async wake on dependency done -> wait-card on S1-02 wakes with CARD_UNBLOCKED/CARD_READY
    epic_mod.claim_card(ep, "S1-01", agent="w1", note="completing")

    def _finish_soon() -> None:
        time.sleep(0.08)
        epic_mod.release_card(ep, "S1-01", status="done", agent="w1", note="done; pytest passed")

    t_done = threading.Thread(target=_finish_soon, daemon=True)
    t_done.start()
    rc_unb = epic_mod.main(["wait-card", "S1-02", "--epic", str(ep_root), "--timeout", "3.0", "--poll-interval", "0.02", "--json"])
    t_done.join(timeout=2.0)
    assert rc_unb == 0
    unb_out = json.loads(capsys.readouterr().out)
    assert unb_out["status"] in ("CARD_UNBLOCKED", "CARD_READY")

    # 5. Closed card -> exit 2 (CARD_CLOSED)
    rc_closed = epic_mod.main(["wait-card", "S1-01", "--epic", str(ep_root), "--timeout", "0.2", "--json"])
    assert rc_closed == 2
    assert json.loads(capsys.readouterr().out)["status"] == "CARD_CLOSED"

    # 6. board watch --wake-on-release wakes with exit 14 and leaves coordinator unread at 0
    rc_bw = epic_mod.main([
        "board", "watch", "S1-02", "--wake-on-release", "--repo", str(repo),
        "--timeout", "0.2", "--poll-interval", "0.02", "--json",
    ])
    assert rc_bw == cns_board.EXIT_CARD_RELEASED == 14
    bw_out = json.loads(capsys.readouterr().out)
    assert bw_out["status"] == "CARD_RELEASED"
    assert bw_out["card_id"] == "S1-02"
    assert cns_board.read_messages(repo, for_agent="coordinator", unread_only=True) == []


@pytest.mark.parametrize("multi_user", [False, True])
def test_reack_owner_inbox_keeps_first_acked_at_monotonic_and_fires_watchdog(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    multi_user: bool,
) -> None:
    """S1-03: Repeated re-acks keep Acked At / first_acked_at monotonic, count re-acks, warn >=3, and never reset watchdog."""
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch, multi_user=multi_user)
    item = epic_mod.escalate_card_budget_breach(
        repo, ep, "S1-03", {"exceeded_reasons": ["tokens 200 >= 100"]}, actor="eos-budget-guard"
    )
    assert item is not None
    entry_id = str(item["id"])

    # First ack occurred 45 minutes ago (beyond 30m watchdog threshold).
    t_first = now - timedelta(minutes=45)
    first_stamp = t_first.astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M ET")
    e0 = epic_mod.ack_owner_inbox(ep, entry_id, by="owner", note="initial budget raise", now=t_first)
    assert e0["acked_at"] == first_stamp
    assert e0["first_acked_at"] == first_stamp
    assert e0["re_ack_count"] == 0
    assert "warning" not in e0

    # Re-ack 3 times right before `now` (e.g. -10m, -5m, -1m).
    for idx, mins_ago in enumerate((10, 5, 1), start=1):
        t_re = now - timedelta(minutes=mins_ago)
        re_stamp = t_re.astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M ET")
        e_re = epic_mod.ack_owner_inbox(
            ep, entry_id, by="coordinator", note=f"re-ack #{idx}", now=t_re
        )
        assert e_re["first_acked_at"] == first_stamp
        assert e_re["acked_at"] == first_stamp
        assert e_re["last_acked_at"] == re_stamp
        assert e_re["re_ack_count"] == idx
        if idx < epic_mod.OWNER_INBOX_RE_ACK_WARN_THRESHOLD:
            assert "warning" not in e_re
        else:
            assert "re-acked 3 time(s)" in str(e_re.get("warning") or "")

    captured = capsys.readouterr()
    assert "WARN: Owner Inbox entry" in captured.err
    assert "re-acked 3 time(s)" in captured.err

    # Re-reading parsed inbox confirms monotonic fields persisted cleanly
    entries = epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
    matching = [e for e in entries if e["id"] == entry_id]
    assert len(matching) == 1
    assert matching[0]["first_acked_at"] == first_stamp
    assert matching[0]["acked_at"] == first_stamp
    assert matching[0]["re_ack_count"] == 3

    # Watchdog still anchors on first_acked_at (~45m ago) and fires raised_budget_unclaimed!
    alerts = _raised_alerts(repo, now)
    assert len(alerts) == 1
    a = alerts[0]
    assert a["card_id"] == "S1-03"
    assert a["anchor"] == "acked_at"
    assert a["idle_minutes"] == pytest.approx(45.0, abs=1.0)
    assert a["first_acked_at"] == first_stamp
    assert a["re_ack_count"] == 3
    assert a["since"] == t_first.strftime("%Y-%m-%dT%H:%M:00Z")


def test_orchestrator_uses_first_acked_at_even_if_acked_at_was_newer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S1-03: Even if Acked At were manually edited newer, orchestrator anchors on first_acked_at."""
    repo, ep, now = _anchor_repo(tmp_path, monkeypatch)
    entry_id = _escalate_and_ack(repo, ep, acked_minutes_ago=5, now=now)
    first_dt = now - timedelta(minutes=50)
    first_stamp = first_dt.astimezone(epic_mod.ET).strftime("%Y-%m-%d %H:%M ET")
    ib_path = epic_mod.owner_inbox_path(ep)
    txt = ib_path.read_text(encoding="utf-8")
    txt = txt.replace(
        f"- **Acked At:**",
        f"- **First Acked At:** {first_stamp}\n- **Acked At:**",
        1,
    )
    ib_path.write_text(txt, encoding="utf-8")

    entries = epic_mod.load_effective_owner_inbox(ep, repo_root=repo)
    assert entries[0]["id"] == entry_id
    assert entries[0]["first_acked_at"] == first_stamp

    alerts = _raised_alerts(repo, now)
    assert len(alerts) == 1
    assert alerts[0]["idle_minutes"] == pytest.approx(50.0, abs=1.0)
