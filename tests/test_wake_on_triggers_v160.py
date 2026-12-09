"""Tests for EOS v1.6.0 mechanical wake_on: conditional trigger engine (S1-02)."""

from __future__ import annotations

import ast
import hashlib
import itertools
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (ROOT, FRAMEWORK):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_sentinel  # noqa: E402
import eos_triggers  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _write_epic(
    repo: Path,
    rel_dir: str,
    epic_id: str,
    *,
    epic_meta_extra: str = "",
) -> Path:
    ep = repo / rel_dir
    (ep / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    extra = f"{epic_meta_extra.rstrip()}\n" if epic_meta_extra.strip() else ""
    (ep / "_eos" / "EPIC.md").write_text(
        f"---\nid: {epic_id}\ntitle: {epic_id}\nstatus: active\n{extra}---\n\n# {epic_id}\n",
        encoding="utf-8",
    )
    return ep


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "deferred",
    hold: bool | None = None,
    visibility: str | None = None,
    tags: list[str] | None = None,
    wake_on_yaml: str | None = None,
) -> Path:
    lines = [
        "---",
        f"id: {card_id}",
        f'title: "Card {card_id}"',
        f"stage: {card_id.split('-', 1)[0]}",
        f"status: {status}",
    ]
    if hold is not None:
        lines.append(f"hold: {'true' if hold else 'false'}")
    if visibility is not None:
        lines.append(f"visibility: {visibility}")
    if tags is not None:
        lines.append(f"tags: {json.dumps(tags)}")
    if wake_on_yaml is not None:
        lines.append(wake_on_yaml.rstrip())
    lines.extend(["---", "", f"# {card_id}", ""])
    p = ep_dir / "_eos" / "work" / f"{card_id}.md"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# 1. Pure Formalizable 32-State Gate
# ---------------------------------------------------------------------------


def test_evaluate_wake_on_gate_all_32_states_and_sovereignty() -> None:
    seen_decisions: set[str] = set()
    for schema_valid, card_is_waiting, condition_met, is_snoozed, human_confirmed in itertools.product(
        [False, True], repeat=5
    ):
        dec = eos_triggers.evaluate_wake_on_gate(
            schema_valid=schema_valid,
            card_is_waiting=card_is_waiting,
            condition_met=condition_met,
            is_snoozed=is_snoozed,
            human_confirmed=human_confirmed,
        )
        # Positional invocation must behave identically to keyword invocation.
        dec_pos = eos_triggers.evaluate_wake_on_gate(
            schema_valid, card_is_waiting, condition_met, is_snoozed, human_confirmed
        )
        assert dec == dec_pos
        assert dec in eos_triggers.WAKE_ON_GATE_DECISIONS
        seen_decisions.add(dec)

        # Sovereignty invariant: never allow wake without human_confirmed=True
        if not human_confirmed:
            assert dec != "allow_human_wake"

        if not schema_valid:
            assert dec == "deny_invalid_schema"
        elif not card_is_waiting:
            assert dec == "noop_not_waiting"
        elif is_snoozed:
            assert dec == "snoozed_defer"
        elif not condition_met:
            assert dec == "waiting_condition_unmet"
        elif human_confirmed:
            assert dec == "allow_human_wake"
        else:
            assert dec == "surface_ready_to_wake"

    assert seen_decisions == set(eos_triggers.WAKE_ON_GATE_DECISIONS)


# ---------------------------------------------------------------------------
# 2. Strict Schema & Hostile Literal Grammar Validation
# ---------------------------------------------------------------------------


def test_validate_wake_on_schema_accepts_valid_shapes_and_empty() -> None:
    assert eos_triggers.validate_wake_on_schema(None) == ([], [])
    assert eos_triggers.validate_wake_on_schema({}) == ([], [])

    errs, warns = eos_triggers.validate_wake_on_schema(
        {
            "mode": "all",
            "snoozed_until": "2026-12-25",
            "date": "2026-12-20",
            "epic_complete": "EPIC_027_V16",
            "card_done": "EPIC_026_AUT/S1-01",
            "git_tag": "release/v1.6.0-rc1",
            "sentinel_ready": "wave1-ready_01.ok",
        },
        card_status="deferred",
    )
    assert errs == []
    assert warns == []

    # Unquoted YAML date (datetime.date) is accepted cleanly
    errs2, warns2 = eos_triggers.validate_wake_on_schema(
        {"date": date(2026, 12, 20)},
        card_status="todo",
        hold=True,
    )
    assert errs2 == []
    assert warns2 == []


@pytest.mark.parametrize(
    "bad_wake_on",
    [
        "2026-12-20",
        ["date"],
        123,
        True,
        {"unknown_key": "x", "date": "2026-12-20"},
        {123: "bad", "date": "2026-12-20"},
        {"mode": "any"},
        {"snoozed_until": "2026-12-20"},
        {"mode": "xor", "date": "2026-12-20"},
        {"mode": "ANY", "date": "2026-12-20"},
        {"mode": None, "date": "2026-12-20"},
        {"date": None},
        {"date": "2026-02-30"},
        {"date": "2026-13-01"},
        {"date": "2026/12/20"},
        {"date": "2026-12-20\n"},
        {"date": " 2026-12-20"},
        {"date": datetime(2026, 12, 20, 10, 0)},
        {"snoozed_until": "not-a-date", "date": "2026-12-20"},
        {"epic_complete": "../EPIC_027"},
        {"epic_complete": "EPIC..027"},
        {"epic_complete": "-EPIC"},
        {"epic_complete": "EPIC 027"},
        {"epic_complete": "A" * 65},
        {"card_done": "/S1-01"},
        {"card_done": "../S1-01"},
        {"card_done": "EPIC_001/S1/01"},
        {"card_done": "EPIC..001/S1-01"},
        {"card_done": "S1-01\n"},
    ],
)
def test_validate_wake_on_schema_rejects_invalid_and_non_mapping(bad_wake_on: Any) -> None:
    errs, _warns = eos_triggers.validate_wake_on_schema(bad_wake_on, card_status="deferred")
    assert errs, f"Expected schema error for {bad_wake_on!r}"


@pytest.mark.parametrize(
    "hostile_tag",
    [
        "-flag",
        "--upload-pack=evil",
        "v1..v2",
        "v1//v2",
        "v1@{0}",
        "v1\\v2",
        "v1 v2",
        "v1\tv2",
        "v1\nv2",
        "v1\x00v2",
        "v1.6.0/",
        "",
        "a" * 129,
        123,
    ],
)
def test_validate_wake_on_schema_rejects_hostile_git_tag(hostile_tag: Any) -> None:
    errs, _ = eos_triggers.validate_wake_on_schema({"git_tag": hostile_tag}, card_status="deferred")
    assert errs, f"Expected git_tag rejection for {hostile_tag!r}"


@pytest.mark.parametrize(
    "hostile_slug",
    [
        "../secret",
        "/etc/passwd",
        "dir/slug",
        "dir\\slug",
        "bad\x00slug",
        "bad\nslug",
        " wave1 ",
        "-wave1",
        "a" * 65,
        "",
        123,
    ],
)
def test_validate_wake_on_schema_rejects_hostile_sentinel_ready(hostile_slug: Any) -> None:
    errs, _ = eos_triggers.validate_wake_on_schema({"sentinel_ready": hostile_slug}, card_status="deferred")
    assert errs, f"Expected sentinel_ready rejection for {hostile_slug!r}"


def test_validate_wake_on_schema_status_placement_rules() -> None:
    for closed in ("done", "dropped", "moved"):
        errs, _ = eos_triggers.validate_wake_on_schema({"date": "2026-12-20"}, card_status=closed)
        assert errs
        errs_held, _ = eos_triggers.validate_wake_on_schema(
            {"date": "2026-12-20"}, card_status=closed, hold=True
        )
        assert errs_held

    for active in ("todo", "in_progress", "blocked"):
        errs, warns = eos_triggers.validate_wake_on_schema(
            {"date": "2026-12-20"}, card_status=active, hold=False
        )
        assert errs == []
        assert len(warns) == 1

        errs_h, warns_h = eos_triggers.validate_wake_on_schema(
            {"date": "2026-12-20"}, card_status=active, hold=True
        )
        assert errs_h == []
        assert warns_h == []

    errs_def, warns_def = eos_triggers.validate_wake_on_schema(
        {"date": "2026-12-20"}, card_status="deferred", hold=False
    )
    assert errs_def == []
    assert warns_def == []


# ---------------------------------------------------------------------------
# 3. Hash Normalization & Snooze Helper
# ---------------------------------------------------------------------------


def test_normalize_wake_on_for_hash_excludes_snoozed_until_and_sorts() -> None:
    assert eos_triggers.normalize_wake_on_for_hash(None) is None
    assert eos_triggers.normalize_wake_on_for_hash({}) is None
    assert eos_triggers.normalize_wake_on_for_hash({"snoozed_until": "2026-12-20"}) is None
    assert eos_triggers.normalize_wake_on_for_hash("invalid") is None

    base = eos_triggers.normalize_wake_on_for_hash(
        {"git_tag": "v1.6.0", "date": date(2026, 12, 20), "mode": "all"}
    )
    snoozed = eos_triggers.normalize_wake_on_for_hash(
        {
            "snoozed_until": "2026-12-30",
            "mode": "all",
            "date": "2026-12-20",
            "git_tag": "v1.6.0",
        }
    )
    assert base == {"date": "2026-12-20", "git_tag": "v1.6.0", "mode": "all"}
    assert list(base.keys()) == ["date", "git_tag", "mode"]
    assert snoozed == base

    edited = eos_triggers.normalize_wake_on_for_hash(
        {"snoozed_until": "2026-12-30", "mode": "any", "date": "2026-12-20", "git_tag": "v1.6.0"}
    )
    assert edited != base


def test_compute_snooze_until() -> None:
    base = date(2026, 12, 9)
    assert eos_triggers.compute_snooze_until(today=base) == "2026-12-16"
    assert eos_triggers.compute_snooze_until(14, today=base) == "2026-12-23"
    for bad in (0, -3, True, "7", 5000):
        with pytest.raises(ValueError):
            eos_triggers.compute_snooze_until(bad, today=base)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 4. All 5 Trigger Types in ANY & ALL Modes + Snooze + Symlink Defense
# ---------------------------------------------------------------------------


def test_evaluate_all_five_triggers_any_and_all_and_snooze(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    _git(repo, "tag", "v1.6.0")

    eos_sentinel.set_sentinel(
        repo,
        "wave1-done",
        status="READY",
        ci_verified_green=False,
        by_agent="coordinator",
    )
    eos_sentinel.set_sentinel(
        repo,
        "wave2-pending",
        status="PENDING",
        ci_verified_green=False,
        by_agent="coordinator",
    )

    epics_index = {
        "EPIC_001_CUR": {"S1-01": "done", "S1-02": "deferred"},
        "EPIC_002_DEP": {"S1-01": "done", "S1-02": "dropped", "S1-03": "moved"},
        "EPIC_003_WIP": {"S1-01": "done", "S1-02": "in_progress"},
        "EPIC_004_EMPTY": {},
    }
    today = date(2026, 12, 9)

    # 1) date trigger
    res_date_met = eos_triggers.evaluate_wake_on(
        {"id": "S1-10", "status": "deferred", "wake_on": {"date": date(2026, 12, 9)}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_date_met["decision"] == "surface_ready_to_wake"
    assert res_date_met["condition_met"] is True
    assert res_date_met["matched_conditions"] == ["date"]

    res_date_wait = eos_triggers.evaluate_wake_on(
        {"id": "S1-11", "status": "deferred", "wake_on": {"date": "2026-12-10"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_date_wait["decision"] == "waiting_condition_unmet"
    assert res_date_wait["unmet_conditions"] == ["date"]

    # 2) epic_complete trigger (requires >=1 card and all done/dropped/moved)
    res_ep_met = eos_triggers.evaluate_wake_on(
        {"id": "S1-12", "status": "deferred", "wake_on": {"epic_complete": "EPIC_002_DEP"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_ep_met["decision"] == "surface_ready_to_wake"

    for non_complete in ("EPIC_003_WIP", "EPIC_004_EMPTY", "EPIC_999_MISSING"):
        r = eos_triggers.evaluate_wake_on(
            {"id": "S1-13", "status": "deferred", "wake_on": {"epic_complete": non_complete}},
            repo_root=repo,
            epic_id="EPIC_001_CUR",
            epics_index=epics_index,
            today=today,
        )
        assert r["decision"] == "waiting_condition_unmet"

    # 3) card_done (same-epic and cross-epic)
    res_cd_same = eos_triggers.evaluate_wake_on(
        {"id": "S1-14", "status": "deferred", "wake_on": {"card_done": "S1-01"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_cd_same["decision"] == "surface_ready_to_wake"

    res_cd_cross_not_done = eos_triggers.evaluate_wake_on(
        {"id": "S1-15", "status": "deferred", "wake_on": {"card_done": "EPIC_002_DEP/S1-02"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_cd_cross_not_done["decision"] == "waiting_condition_unmet"

    # 4) git_tag
    res_tag_met = eos_triggers.evaluate_wake_on(
        {"id": "S1-16", "status": "deferred", "wake_on": {"git_tag": "v1.6.0"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        today=today,
    )
    assert res_tag_met["decision"] == "surface_ready_to_wake"

    res_tag_miss = eos_triggers.evaluate_wake_on(
        {"id": "S1-17", "status": "deferred", "wake_on": {"git_tag": "v9.9.9"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        today=today,
    )
    assert res_tag_miss["decision"] == "waiting_condition_unmet"

    # 5) sentinel_ready (require_ci=False)
    res_sent_met = eos_triggers.evaluate_wake_on(
        {"id": "S1-18", "status": "deferred", "wake_on": {"sentinel_ready": "wave1-done"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        today=today,
    )
    assert res_sent_met["decision"] == "surface_ready_to_wake"

    res_sent_pend = eos_triggers.evaluate_wake_on(
        {"id": "S1-19", "status": "deferred", "wake_on": {"sentinel_ready": "wave2-pending"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        today=today,
    )
    assert res_sent_pend["decision"] == "waiting_condition_unmet"

    # mode: any vs all
    combo = {
        "date": "2099-01-01",
        "git_tag": "v1.6.0",
        "epic_complete": "EPIC_002_DEP",
        "card_done": "S1-01",
        "sentinel_ready": "wave1-done",
    }
    res_any = eos_triggers.evaluate_wake_on(
        {"id": "S1-20", "status": "deferred", "wake_on": {"mode": "any", **combo}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_any["decision"] == "surface_ready_to_wake"
    assert res_any["condition_met"] is True
    assert set(res_any["matched_conditions"]) == {"card_done", "epic_complete", "git_tag", "sentinel_ready"}
    assert res_any["unmet_conditions"] == ["date"]

    res_all_unmet = eos_triggers.evaluate_wake_on(
        {"id": "S1-21", "status": "deferred", "wake_on": {"mode": "all", **combo}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_all_unmet["decision"] == "waiting_condition_unmet"
    assert res_all_unmet["condition_met"] is False

    res_all_met = eos_triggers.evaluate_wake_on(
        {"id": "S1-22", "status": "todo", "hold": True, "wake_on": {"mode": "all", **combo, "date": "2026-12-01"}},
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        epics_index=epics_index,
        today=today,
    )
    assert res_all_met["decision"] == "surface_ready_to_wake"
    assert res_all_met["condition_met"] is True

    # snoozed_until overrides satisfied condition until snooze date arrives
    res_snoozed = eos_triggers.evaluate_wake_on(
        {
            "id": "S1-23",
            "status": "deferred",
            "wake_on": {"date": "2026-12-01", "snoozed_until": "2026-12-10"},
        },
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        today=date(2026, 12, 9),
    )
    assert res_snoozed["decision"] == "snoozed_defer"
    assert res_snoozed["is_snoozed"] is True
    assert res_snoozed["condition_met"] is True

    res_unsnoozed = eos_triggers.evaluate_wake_on(
        {
            "id": "S1-23",
            "status": "deferred",
            "wake_on": {"date": "2026-12-01", "snoozed_until": "2026-12-09"},
        },
        repo_root=repo,
        epic_id="EPIC_001_CUR",
        today=date(2026, 12, 9),
    )
    assert res_unsnoozed["decision"] == "surface_ready_to_wake"
    assert res_unsnoozed["is_snoozed"] is False


def test_sentinel_symlink_fails_closed(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    sdir = eos_sentinel.sentinels_dir(repo)
    sdir.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps({"status": "READY", "ci_verified_green": True}), encoding="utf-8")
    (sdir / "evil-link.json").symlink_to(outside)

    res = eos_triggers.evaluate_wake_on(
        {"id": "S1-01", "status": "deferred", "wake_on": {"sentinel_ready": "evil-link"}},
        repo_root=repo,
        epic_id="EPIC_001_TST",
        today=date(2026, 12, 9),
    )
    assert res["decision"] == "waiting_condition_unmet"
    assert res["condition_met"] is False
    assert "unsafe symlink" in res["condition_details"]["sentinel_ready"]["detail"].lower()


# ---------------------------------------------------------------------------
# 5. Repo Scan, exclude_private Filtering & Read-Only Non-Mutation Proof
# ---------------------------------------------------------------------------


def _snapshot_tree_hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts:
            continue
        if p.is_file() and not p.is_symlink():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_scan_repo_wake_triggers_privacy_and_readonly(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    _git(repo, "tag", "v1.6.0")

    # Configure local private stream + privacy policy
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    (local_dir / "eos_local_streams.yaml").write_text(
        "streams:\n  - id: founder-private\n    kind: epic_stream\n    path: .eos-local/private/EPIC_900_PRV\n    private: true\n",
        encoding="utf-8",
    )
    (local_dir / "privacy_policy.yaml").write_text(
        "force_private_tags:\n  - secret-tag\n",
        encoding="utf-8",
    )

    ep_dep = _write_epic(repo, "specs/EPIC_001_DEP", "EPIC_001_DEP")
    _write_card(ep_dep, "S1-01", status="done")

    ep_pub = _write_epic(repo, "specs/EPIC_002_PUB", "EPIC_002_PUB")
    _write_card(
        ep_pub,
        "S1-01",
        status="deferred",
        wake_on_yaml="wake_on:\n  epic_complete: EPIC_001_DEP\n",
    )
    _write_card(
        ep_pub,
        "S1-02",
        status="deferred",
        wake_on_yaml="wake_on:\n  date: 2026-12-01\n  snoozed_until: 2026-12-20\n",
    )
    _write_card(
        ep_pub,
        "S1-03",
        status="deferred",
        wake_on_yaml="wake_on:\n  git_tag: --evil-flag\n",
    )
    _write_card(
        ep_pub,
        "S1-04",
        status="todo",
        hold=False,
        wake_on_yaml="wake_on:\n  git_tag: v1.6.0\n",
    )
    # Card marked private via visibility and via force_private_tags
    _write_card(
        ep_pub,
        "S1-05",
        status="deferred",
        visibility="private",
        wake_on_yaml="wake_on:\n  date: 2026-12-01\n",
    )
    _write_card(
        ep_pub,
        "S1-06",
        status="deferred",
        tags=["secret-tag"],
        wake_on_yaml="wake_on:\n  date: 2026-12-01\n",
    )

    ep_priv = _write_epic(
        repo,
        ".eos-local/private/EPIC_900_PRV",
        "EPIC_900_PRV",
        epic_meta_extra="visibility: private",
    )
    _write_card(
        ep_priv,
        "S1-01",
        status="deferred",
        wake_on_yaml="wake_on:\n  date: 2026-12-01\n",
    )

    before_hashes = _snapshot_tree_hashes(repo)

    # Public scan (exclude_private=True)
    pub_scan = eos_triggers.scan_repo_wake_triggers(
        repo,
        exclude_private=True,
        today=date(2026, 12, 9),
    )
    woken_ids = [(r["epic_id"], r["card_id"]) for r in pub_scan["woken_candidates"]]
    waiting_ids = [(r["epic_id"], r["card_id"]) for r in pub_scan["waiting_triggers"]]
    invalid_ids = [(r["epic_id"], r["card_id"]) for r in pub_scan["invalid_triggers"]]

    assert woken_ids == [("EPIC_002_PUB", "S1-01")]
    assert waiting_ids == [("EPIC_002_PUB", "S1-02")]
    assert invalid_ids == [("EPIC_002_PUB", "S1-03")]
    assert pub_scan["summary"]["woken_count"] == 1
    assert pub_scan["summary"]["waiting_count"] == 1
    assert pub_scan["summary"]["snoozed_count"] == 1
    assert pub_scan["summary"]["invalid_count"] == 1
    assert pub_scan["summary"]["inactive_warnings_count"] == 1
    assert pub_scan["summary"]["exclude_private"] is True

    # Ensure zero private cards/epics leaked in public scan
    serialized = json.dumps(pub_scan)
    assert "EPIC_900_PRV" not in serialized
    assert "S1-05" not in serialized
    assert "S1-06" not in serialized

    # Local scan (exclude_private=False) includes private cards & private epic
    full_scan = eos_triggers.scan_repo_wake_triggers(
        repo,
        exclude_private=False,
        today=date(2026, 12, 9),
    )
    full_woken = {(r["epic_id"], r["card_id"]) for r in full_scan["woken_candidates"]}
    assert full_woken == {
        ("EPIC_002_PUB", "S1-01"),
        ("EPIC_002_PUB", "S1-05"),
        ("EPIC_002_PUB", "S1-06"),
        ("EPIC_900_PRV", "S1-01"),
    }

    # epic_filter still evaluates cross-epic conditions cleanly
    filtered = eos_triggers.scan_repo_wake_triggers(
        repo,
        epic_filter="EPIC_002_PUB",
        exclude_private=True,
        today=date(2026, 12, 9),
    )
    assert [(r["epic_id"], r["card_id"]) for r in filtered["woken_candidates"]] == [("EPIC_002_PUB", "S1-01")]

    # Read-only guarantee: zero repo file mutations
    after_hashes = _snapshot_tree_hashes(repo)
    assert after_hashes == before_hashes


def test_eos_triggers_has_no_network_imports_or_shell_true() -> None:
    src_path = FRAMEWORK / "eos_triggers.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), str(src_path))
    forbidden_modules = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "ftplib", "smtplib"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in forbidden_modules
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden_modules
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                    assert kw.value.value is not True
