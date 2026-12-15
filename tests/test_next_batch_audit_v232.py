"""Comprehensive tests for SwarmCNS v2.3.2 Next-Batch Triage Audit & Policy Gate."""

from __future__ import annotations

import itertools
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_backlog  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_followon  # noqa: E402
import cns_intake  # noqa: E402
import epic as epic_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    epic_mod.clear_path_caches()
    return fake_home


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _make_repo(tmp_path: Path, name: str = "nb_repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / ".gitignore").write_text(
        "\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )
    return repo


def _set_card_meta(card_path: Path, updates: dict[str, object]) -> None:
    text = card_path.read_text(encoding="utf-8")
    fm_text, body, _n = epic_mod.split_front_matter(text)
    meta = cns_config.yaml_safe_load(fm_text or "") or {}
    meta.update(updates)
    dumped = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True)
    card_path.write_text(f"---\n{dumped}---\n\n{body.lstrip()}", encoding="utf-8")


_REQUIRED_ITEM_KEYS = {
    "id",
    "uid",
    "epic",
    "title",
    "category",
    "severity",
    "status",
    "review_status",
    "quarantine",
    "visibility",
    "autopilot_tier",
    "auto_action",
    "recommended_action",
    "recommended_cmd",
}


# ---------------------------------------------------------------------------
# 1. Exhaustive 512-state Policy Matrix & Lean Parity
# ---------------------------------------------------------------------------


def _lean_reference_gate(
    category: str,
    is_quarantined: bool,
    is_private: bool,
    exclude_private: bool,
    has_decision_gate: bool,
    autopilot_enabled: bool,
    autopilot_tier2_allowed: bool,
) -> tuple[bool, str, str]:
    if exclude_private and is_private:
        return (False, "filtered_private", "exclude")
    if is_quarantined:
        return (True, "tier3_human_approval", "escalate_human")
    if has_decision_gate:
        return (True, "tier3_human_approval", "escalate_human")
    if category in ("quarantined_intake", "draft_or_blocked", "planned_epic", "unknown"):
        return (True, "tier3_human_approval", "escalate_human")
    if category == "closeout_candidate":
        return (
            True,
            "tier1_auto_safe",
            "auto_execute" if autopilot_enabled else "suggest",
        )
    if category in ("ready_quick_win", "open_followon", "fast_filed"):
        if autopilot_enabled and autopilot_tier2_allowed:
            return (True, "tier2_policy_bounded", "auto_execute")
        return (True, "tier3_human_approval", "suggest")
    return (True, "tier3_human_approval", "escalate_human")


def test_classify_next_batch_tier_exhaustive_512_state_matrix() -> None:
    categories = (
        "quarantined_intake",
        "fast_filed",
        "open_followon",
        "closeout_candidate",
        "draft_or_blocked",
        "ready_quick_win",
        "planned_epic",
        "unknown",
    )
    count = 0
    for cat, q, priv, excl, gate, ap, t2 in itertools.product(
        categories,
        (False, True),
        (False, True),
        (False, True),
        (False, True),
        (False, True),
        (False, True),
    ):
        count += 1
        res = cns_backlog.classify_next_batch_tier(
            category=cat,
            is_quarantined=q,
            is_private=priv,
            exclude_private=excl,
            has_decision_gate=gate,
            autopilot_enabled=ap,
            autopilot_tier2_allowed=t2,
        )
        exp_allowed, exp_tier, exp_action = _lean_reference_gate(cat, q, priv, excl, gate, ap, t2)
        assert (res["allowed"], res["tier"], res["auto_action"]) == (exp_allowed, exp_tier, exp_action)

        # Invariant 1: privacy filter always excludes
        if excl and priv:
            assert res["allowed"] is False
            assert res["tier"] == "filtered_private"
            assert res["auto_action"] == "exclude"
        else:
            assert res["allowed"] is True
            assert res["tier"] in cns_backlog.NEXT_BATCH_TIERS

        # Invariant 2: quarantine NEVER auto-executes and requires tier3 human approval
        if q or cat == "quarantined_intake":
            assert res["auto_action"] != "auto_execute"
            if not (excl and priv):
                assert res["tier"] == "tier3_human_approval"
                assert res["auto_action"] == "escalate_human"

        # Invariant 3: decision gates NEVER auto-execute
        if gate:
            assert res["auto_action"] != "auto_execute"

        # Invariant 4: interactive mode (autopilot_enabled=False) NEVER auto-executes
        if not ap:
            assert res["auto_action"] != "auto_execute"

        # Invariant 5: non-quarantined, non-gated closeout_candidate with autopilot=True is tier1 auto_execute
        if cat == "closeout_candidate" and not q and not gate and ap and not (excl and priv):
            assert res["tier"] == "tier1_auto_safe"
            assert res["auto_action"] == "auto_execute"

    assert count == 512

    # Arbitrary unknown string fails closed
    unk = cns_backlog.classify_next_batch_tier(
        category="made_up_bucket",
        is_quarantined=False,
        is_private=False,
        autopilot_enabled=True,
        autopilot_tier2_allowed=True,
    )
    assert unk["tier"] == "tier3_human_approval"
    assert unk["auto_action"] == "escalate_human"


def test_lean_next_batch_policy_gate_matrix_hygiene() -> None:
    lean_file = ROOT / "formal" / "lean" / "CnsFormal" / "NextBatchPolicyGateMatrix.lean"
    assert lean_file.is_file()
    txt = lean_file.read_text(encoding="utf-8")
    assert "namespace CnsFormal.NextBatchPolicyGateMatrix" in txt
    assert "end CnsFormal.NextBatchPolicyGateMatrix" in txt
    assert not re.search(r"\b(sorry|admit|axiom)\b", txt)
    for thm in (
        "privacy_filter_always_excludes",
        "quarantined_flag_never_auto_executes",
        "quarantined_category_never_auto_executes",
        "decision_gate_never_auto_executes",
        "interactive_mode_never_auto_executes",
        "closeout_candidate_autopilot_tier1_auto_safe",
    ):
        assert thm in txt


# ---------------------------------------------------------------------------
# 2. All 6 Buckets + Edge Cases + Modes
# ---------------------------------------------------------------------------


def _build_multi_bucket_repo(tmp_path: Path) -> Path:
    repo = _make_repo(tmp_path, "multi_bucket")

    # 1. Quarantined intake drop in default triage_inbox (.cns-local/streams/inbox)
    cns_intake.create_intake_drop(
        repo,
        title="External user bug report from email",
        source_channel="email_gmail",
        body="User hit a timeout.",
        target_stream="inbox",
    )

    # 2. Small active epic (<= 3 open cards):
    #    - 1 fast_filed card
    #    - 1 draft card (needs_review_or_blocked)
    #    - 1 ready quick win (todo, no deps)
    small_dir = repo / "specs" / "EPIC_001_SML"
    epic_mod.init_epic(small_dir, "EPIC_001_SML", "Small Quick-Win Epic", scope="Small tasks")
    small_ep = epic_mod.load_epic(small_dir)

    p_ff = epic_mod.new_card(small_ep, "S1-01", "Fast-filed quick card", "S1", status="todo")
    _set_card_meta(p_ff, {"fast_filed": True})

    p_draft = epic_mod.new_card(small_ep, "S1-02", "Draft working note card", "S1", status="todo")
    _set_card_meta(p_draft, {"review_status": "draft"})

    epic_mod.new_card(
        small_ep,
        "S1-03",
        "Ready quick win card",
        "S1",
        status="todo",
        acceptance="Quick win passes unit tests.",
    )

    # 3. Blocked & awaiting_human & quarantined non-inbox card in another epic
    blk_dir = repo / "specs" / "EPIC_002_BLK"
    epic_mod.init_epic(blk_dir, "EPIC_002_BLK", "Blocked & Quarantined Epic", scope="Triage cases")
    blk_ep = epic_mod.load_epic(blk_dir)

    p_blk = epic_mod.new_card(blk_ep, "S1-01", "Blocked awaiting API key", "S1", status="blocked")
    _set_card_meta(p_blk, {"awaiting": "owner", "awaiting_human": True})

    p_q2 = epic_mod.new_card(blk_ep, "S1-02", "Quarantined non-inbox card", "S1", status="todo")
    _set_card_meta(p_q2, {"quarantine": True})

    # 4. Closeout candidate epic (>= 1 done, 0 open/todo/in_progress/blocked)
    cls_dir = repo / "specs" / "EPIC_003_CLS"
    epic_mod.init_epic(cls_dir, "EPIC_003_CLS", "Completed Ready for Closeout", scope="Ship it")
    cls_ep = epic_mod.load_epic(cls_dir)
    epic_mod.new_card(cls_ep, "S1-01", "Already done feature", "S1", status="done", evidence=["pytest ok"])

    # 5. Larger planned epic (> 3 open cards):
    #    - 3 normal todo cards (no deps) + 1 todo card depending on S1-01 (not ready!) + 1 bug card (quick win!)
    big_dir = repo / "specs" / "EPIC_004_BIG"
    epic_mod.init_epic(big_dir, "EPIC_004_BIG", "Large Planned Epic", scope="Multi-card roadmap")
    big_ep = epic_mod.load_epic(big_dir)
    epic_mod.new_card(big_ep, "S1-01", "Planned task one", "S1", status="todo")
    epic_mod.new_card(big_ep, "S1-02", "Planned task two", "S1", status="todo")
    epic_mod.new_card(big_ep, "S1-03", "Planned task three", "S1", status="todo")
    epic_mod.new_card(big_ep, "S1-04", "Blocked on S1-01 dependency", "S1", status="todo", depends_on=["S1-01"])
    epic_mod.new_card(big_ep, "BUG-01", "Urgent bug in large epic", "BUG", status="todo", kind="bug", severity="P0")

    # 6. Open follow-ons (1 implied + 1 decision)
    cns_followon.add_followon(
        repo,
        kind="implied",
        title="Check sibling callers after refactor",
        severity="P1",
        source_epic="EPIC_001_SML",
        visibility="public",
    )
    cns_followon.add_followon(
        repo,
        kind="decision",
        title="Choose cache eviction policy",
        severity="P2",
        source_epic="EPIC_004_BIG",
        visibility="public",
    )

    return repo


def test_build_next_batch_audit_all_six_buckets_interactive_and_autopilot(tmp_path: Path) -> None:
    repo = _build_multi_bucket_repo(tmp_path)

    # Interactive mode
    audit = cns_backlog.build_next_batch_audit(repo, mode="interactive")
    assert audit["schema_version"] == 1
    assert audit["mode"] == "interactive"
    assert audit["exclude_private"] is False
    # JSON serializable & deterministic
    serialized_1 = json.dumps(audit, sort_keys=True)
    serialized_2 = json.dumps(cns_backlog.build_next_batch_audit(repo, mode="interactive"), sort_keys=True)
    assert serialized_1 == serialized_2

    buckets = audit["buckets"]
    summary = audit["summary"]

    assert summary["quarantined_intake"] == 2
    assert summary["fast_filed"] == 1
    assert summary["open_followons"] == 2
    assert summary["closeout_candidates"] == 1
    assert summary["needs_review_or_blocked"] == 2
    # S1-03 in EPIC_001_SML + BUG-01 in EPIC_004_BIG
    assert summary["ready_quick_wins"] == 2
    # S1-01, S1-02, S1-03 in EPIC_004_BIG (S1-04 has unmet dependency!)
    assert summary["planned_epics"] == 3
    assert summary["total_actionable"] == 13
    assert summary["tier1_count"] + summary["tier2_count"] + summary["tier3_count"] == summary["total_actionable"]

    # Required keys on every item
    for bname, items in buckets.items():
        for item in items:
            assert _REQUIRED_ITEM_KEYS.issubset(item.keys()), f"Missing keys in {bname}: {item}"
            assert item["auto_action"] != "auto_execute", f"Interactive mode auto-executed {item}"

    # Verify dependency-blocked S1-04 is excluded from planned_epics
    planned_ids = {it["id"] for it in buckets["planned_epics"]}
    assert planned_ids == {"S1-01", "S1-02", "S1-03"}

    # Verify BUG-01 is ranked first in ready_quick_wins due to P0 severity
    assert buckets["ready_quick_wins"][0]["id"] == "BUG-01"
    assert buckets["ready_quick_wins"][1]["id"] == "S1-03"

    # Autopilot mode with tier2 disabled: only closeout_candidate is tier1 auto_execute
    ap_t1 = cns_backlog.build_next_batch_audit(repo, mode="autopilot", autopilot_tier2_allowed=False)
    assert ap_t1["summary"]["tier1_count"] == 1
    assert ap_t1["summary"]["tier2_count"] == 0
    assert len(ap_t1["autopilot_plan"]["auto_safe"]) == 1
    assert ap_t1["autopilot_plan"]["auto_safe"][0]["id"] == "EPIC_003_CLS"
    assert ap_t1["autopilot_plan"]["auto_safe"][0]["auto_action"] == "auto_execute"

    # Autopilot mode with tier2 enabled:
    # - Tier 1: EPIC_003_CLS (1)
    # - Tier 2: fast_filed (1) + non-decision open_followon (1) + ready_quick_wins (2) = 4
    # - Tier 3: quarantined_intake (2) + needs_review_or_blocked (2) + planned_epics (3) + decision follow-on (1) = 8
    ap_t2 = cns_backlog.build_next_batch_audit(repo, mode="autopilot", autopilot_tier2_allowed=True)
    assert ap_t2["summary"]["tier1_count"] == 1
    assert ap_t2["summary"]["tier2_count"] == 4
    assert ap_t2["summary"]["tier3_count"] == 8
    for q_item in ap_t2["buckets"]["quarantined_intake"]:
        assert q_item["quarantine"] is True
        assert q_item["autopilot_tier"] == "tier3_human_approval"
        assert q_item["auto_action"] == "escalate_human"
    for esc in ap_t2["autopilot_plan"]["escalate_human"]:
        assert esc["auto_action"] == "escalate_human"


def test_include_planned_epics_false_omits_planned_epics(tmp_path: Path) -> None:
    repo = _build_multi_bucket_repo(tmp_path)
    audit = cns_backlog.build_next_batch_audit(repo, include_planned_epics=False)
    assert audit["buckets"]["planned_epics"] == []
    assert audit["summary"]["planned_epics"] == 0
    assert audit["summary"]["ready_quick_wins"] == 2


def test_exclude_private_zero_leak(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "priv_repo")

    # Public ready card
    pub_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public Epic", scope="Public work")
    pub_ep = epic_mod.load_epic(pub_dir)
    epic_mod.new_card(pub_ep, "S1-01", "Public ready task", "S1", status="todo")

    # Private card inside public epic (visibility: private)
    p_priv_card = epic_mod.new_card(
        pub_ep,
        "S1-02",
        "SECRET_CARD_SHOULD_NEVER_LEAK",
        "S1",
        status="todo",
    )
    _set_card_meta(p_priv_card, {"visibility": "private"})

    # Private epic under internal/private/ (gitignored)
    (repo / ".gitignore").write_text(
        (repo / ".gitignore").read_text(encoding="utf-8") + "\ninternal/private/\n",
        encoding="utf-8",
    )
    priv_dir = repo / "internal" / "private" / "EPIC_900_PRV"
    epic_mod.init_epic(priv_dir, "EPIC_900_PRV", "SECRET_PRIVATE_EPIC", scope="Private ops")
    priv_ep = epic_mod.load_epic(priv_dir)
    epic_mod.new_card(priv_ep, "S1-01", "SECRET_PRIVATE_EPIC_TASK", "S1", status="todo")

    # Quarantined intake in private .cns-local/streams/inbox
    cns_intake.create_intake_drop(
        repo,
        title="SECRET_INBOX_INTAKE_DROP",
        source_channel="email_gmail",
        body="Private sender detail.",
        target_stream="inbox",
    )

    # Private follow-on
    cns_followon.add_followon(
        repo,
        kind="implied",
        title="SECRET_PRIVATE_FOLLOWON",
        visibility="local_private",
    )

    # Unfiltered includes private items
    unfiltered = cns_backlog.build_next_batch_audit(repo, exclude_private=False)
    unfiltered_json = json.dumps(unfiltered)
    assert "SECRET_CARD_SHOULD_NEVER_LEAK" in unfiltered_json
    assert "SECRET_PRIVATE_EPIC" in unfiltered_json
    assert "SECRET_INBOX_INTAKE_DROP" in unfiltered_json
    assert "SECRET_PRIVATE_FOLLOWON" in unfiltered_json

    # Filtered strictly excludes all private artifacts
    filtered = cns_backlog.build_next_batch_audit(repo, exclude_private=True)
    filtered_json = json.dumps(filtered)
    filtered_text = cns_backlog.format_next_batch_audit(filtered)
    for secret_marker in (
        "SECRET_CARD_SHOULD_NEVER_LEAK",
        "SECRET_PRIVATE_EPIC",
        "SECRET_PRIVATE_EPIC_TASK",
        "SECRET_INBOX_INTAKE_DROP",
        "SECRET_PRIVATE_FOLLOWON",
        "EPIC_900_PRV",
    ):
        assert secret_marker not in filtered_json
        assert secret_marker not in filtered_text

    assert filtered["summary"]["total_actionable"] == 1
    assert [it["id"] for it in filtered["buckets"]["ready_quick_wins"]] == ["S1-01"]


def test_limit_cap_and_formatting(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "limit_repo")

    # Empty repo formatting
    empty_audit = cns_backlog.build_next_batch_audit(repo)
    assert empty_audit["summary"]["total_actionable"] == 0
    empty_txt = cns_backlog.format_next_batch_audit(empty_audit)
    assert "0 actionable" in empty_txt
    assert "clear" in empty_txt.lower()

    # Create 5 ready cards across two small epics (3 + 2)
    ep1_dir = repo / "specs" / "EPIC_001_LM1"
    epic_mod.init_epic(ep1_dir, "EPIC_001_LM1", "Limit Epic 1", scope="Limit test")
    ep1 = epic_mod.load_epic(ep1_dir)
    for idx in range(1, 4):
        epic_mod.new_card(ep1, f"S1-0{idx}", f"Task {idx}", "S1", status="todo")

    ep2_dir = repo / "specs" / "EPIC_002_LM2"
    epic_mod.init_epic(ep2_dir, "EPIC_002_LM2", "Limit Epic 2", scope="Limit test 2")
    ep2 = epic_mod.load_epic(ep2_dir)
    for idx in range(1, 3):
        epic_mod.new_card(ep2, f"S1-0{idx}", f"Second epic task {idx}", "S1", status="todo")

    capped = cns_backlog.build_next_batch_audit(repo, limit=2)
    assert capped["truncated"] is True
    assert capped["limit"] == 2
    assert len(capped["buckets"]["ready_quick_wins"]) == 2
    assert capped["summary"]["ready_quick_wins"] == 5
    assert capped["summary"]["total_actionable"] == 5

    rendered = cns_backlog.format_next_batch_audit(capped)
    assert "Next-Batch Triage Audit (5 actionable | mode=interactive)" in rendered
    assert "Ready Quick Wins [5] (showing 2 of 5)" in rendered
    assert "$ cns claim " in rendered
    assert "limit=2" in rendered


def test_all_recommended_cmds_parse_cleanly_in_epic_cli(tmp_path: Path) -> None:
    import shlex

    repo = _make_repo(tmp_path, "cmd_parse_repo")
    # Populate every single bucket: quarantined intake, fast_filed, closeout, draft, blocked, quick win, planned, follow-on
    inb_dir = repo / "specs" / "EPIC_009_INB"
    epic_mod.init_epic(inb_dir, "EPIC_009_INB", "Triage Inbox", scope="Inbox")
    inb_ep = epic_mod.load_epic(inb_dir)
    epic_mod.new_card(
        inb_ep, "INB-20261215-001", "External drop", "S1", status="todo",
        extra_meta={"quarantine": True, "trust_tier": "untrusted_external"},
    )
    epic_mod.new_card(
        inb_ep, "S1-02", "Fast filed card", "S1", status="todo",
        created_by="owner", extra_meta={"fast_filed": True},
    )

    done_dir = repo / "specs" / "EPIC_001_CLS"
    epic_mod.init_epic(done_dir, "EPIC_001_CLS", "Completed Epic", scope="Closeout test")
    done_ep = epic_mod.load_epic(done_dir)
    epic_mod.new_card(done_ep, "S1-01", "Done item", "S1", status="done")

    work_dir = repo / "specs" / "EPIC_002_WRK"
    epic_mod.init_epic(work_dir, "EPIC_002_WRK", "Work Epic", scope="Work test")
    work_ep = epic_mod.load_epic(work_dir)
    epic_mod.new_card(work_ep, "S1-01", "Draft note", "S1", status="todo", extra_meta={"review_status": "draft"})
    epic_mod.new_card(work_ep, "S1-02", "Blocked item", "S1", status="blocked")
    epic_mod.new_card(work_ep, "S1-03", "Ready quick win", "S1", status="todo")

    cns_followon.add_followon(repo, title="Check implied follow-on", kind="implied", severity="P2", visibility="public")
    cns_followon.add_followon(repo, title="Approve release policy", kind="decision", severity="P1", visibility="public")

    audit = cns_backlog.build_next_batch_audit(repo, limit=50)
    parser = epic_mod.build_parser(_pre_repo_root=repo)
    cmds_checked = 0
    for bucket_name, items in audit["buckets"].items():
        for item in items:
            cmd = str(item.get("recommended_cmd") or "").strip()
            assert cmd.startswith("cns "), f"Unexpected recommended_cmd in {bucket_name}: {cmd!r}"
            argv = shlex.split(cmd)[1:]
            parsed = parser.parse_args(argv)
            assert getattr(parsed, "cmd", None), f"Failed to parse {cmd!r}"
            cmds_checked += 1
    assert cmds_checked >= 7


def test_mixed_public_private_epic_not_false_closeout_under_exclude_private(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "mixed_closeout_repo")
    ep_dir = repo / "specs" / "EPIC_003_MIX"
    epic_mod.init_epic(ep_dir, "EPIC_003_MIX", "Mixed Epic", scope="Mixed public/private test")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "Public done card", "S1", status="done", visibility="public")
    # Write an open private card directly into work/ to simulate mixed-visibility epic
    priv_card = ep.work / "S1-02.md"
    priv_card.write_text(
        "---\nid: S1-02\ntitle: Open private card\nstage: S1\nstatus: todo\nvisibility: local_private\n---\n\n# S1-02\n",
        encoding="utf-8",
    )
    audit = cns_backlog.build_next_batch_audit(repo, exclude_private=True)
    closeout_epics = [it["epic"] for it in audit["buckets"]["closeout_candidates"]]
    assert "EPIC_003_MIX" not in closeout_epics
