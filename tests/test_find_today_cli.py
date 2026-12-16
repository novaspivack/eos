"""Tests for SwarmCNS v2.4.0 find --since/--touched-today, cns today, and mode=ro card_index (S1-01)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
import sys
import time
from zoneinfo import ZoneInfo

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_recall  # noqa: E402
import epic as epic_mod  # noqa: E402

_ET_TZ = ZoneInfo("America/New_York")


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _write_file(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_epic(repo: Path, rel_epic: str = "specs/EPIC_001_DAY", *, private: bool = False) -> Path:
    ep_dir = repo / rel_epic
    (ep_dir / "_cns" / "work").mkdir(parents=True, exist_ok=True)
    priv_line = "visibility: private\nprivate: true\n" if private else ""
    _write_file(
        ep_dir / "_cns" / "EPIC.md",
        f"---\nid: {ep_dir.name}\ntitle: {ep_dir.name}\nstatus: active\n{priv_line}---\n\n# {ep_dir.name}\n",
    )
    return ep_dir


def _make_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str,
    status: str = "todo",
    updated: str | None = None,
    agent: str | None = None,
    owner: str | None = None,
    author: str | None = None,
    hold: bool = False,
    awaiting: str | None = None,
    reads_paths: list[str] | None = None,
    owns_paths: list[str] | None = None,
    visibility: str | None = None,
    acceptance: str = "Passes pytest.",
) -> Path:
    meta: dict[str, object] = {
        "id": card_id,
        "title": title,
        "stage": "S1",
        "status": status,
        "depends_on": [],
        "owns_paths": owns_paths or [],
    }
    if updated is not None:
        meta["updated"] = updated
    if agent is not None:
        meta["agent"] = agent
    if owner is not None:
        meta["owner"] = owner
    if author is not None:
        meta["author"] = author
    if hold:
        meta["hold"] = True
    if awaiting is not None:
        meta["awaiting"] = awaiting
        meta["question"] = "Approve?"
    if reads_paths is not None:
        meta["reads_paths"] = reads_paths
    if visibility is not None:
        meta["visibility"] = visibility
    fm = yaml.safe_dump(meta, sort_keys=False)
    return _write_file(
        ep_dir / "_cns" / "work" / f"{card_id}.md",
        f"---\n{fm}---\n\n# {card_id} — {title}\n\n## Acceptance\n\n{acceptance}\n",
    )


def test_parse_since_formats_and_touched_today_et(tmp_path: Path) -> None:
    now_dt = datetime(2026, 12, 16, 14, 30, 0, tzinfo=_ET_TZ)
    now_ep = now_dt.timestamp()
    assert cns_recall.midnight_et_epoch(now_epoch=now_ep) == datetime(2026, 12, 16, 0, 0, 0, tzinfo=_ET_TZ).timestamp()
    assert cns_recall.parse_since_cutoff_epoch("30m", now_epoch=now_ep) == pytest.approx(now_ep - 1800)
    assert cns_recall.parse_since_cutoff_epoch("24h", now_epoch=now_ep) == pytest.approx(now_ep - 86400)
    assert cns_recall.parse_since_cutoff_epoch("7d", now_epoch=now_ep) == pytest.approx(now_ep - 7 * 86400)
    assert cns_recall.parse_since_cutoff_epoch("2026-12-15", now_epoch=now_ep) == datetime(2026, 12, 15, 0, 0, 0, tzinfo=_ET_TZ).timestamp()
    assert cns_recall.parse_since_cutoff_epoch("2026-12-16T10:00:00Z", now_epoch=now_ep) == datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc).timestamp()

    with pytest.raises(ValueError):
        cns_recall.parse_since_cutoff_epoch("invalid-window")

    repo = tmp_path / "since_repo"
    ep = _make_epic(repo)
    now_utc = datetime.now(timezone.utc)
    now_et = datetime.now(_ET_TZ)
    today_str = now_et.strftime("%Y-%m-%d")
    yesterday_str = (now_et - timedelta(days=2)).strftime("%Y-%m-%d")

    _make_card(ep, "S1-01", title="Recent 10m ISO", status="done", updated=(now_utc - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    _make_card(ep, "S1-02", title="Recent 3h ISO", status="todo", updated=(now_utc - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    _make_card(ep, "S1-03", title="Date-only today ET", status="todo", updated=today_str)
    _make_card(ep, "S1-04", title="Old 2 days ago", status="done", updated=yesterday_str)
    p_nometa = _make_card(ep, "S1-05", title="No updated field uses mtime", status="todo", updated=None)
    # Force S1-05 mtime to 20s ago so it sorts newest via mtime fallback
    ts_future = time.time() - 5.0
    os.utime(p_nometa, (ts_future, ts_future))

    res_30m = cns_recall.search_cards_index(repo, since="30m")
    assert {m["card_id"] for m in res_30m["matches"]} == {"S1-01", "S1-05"}
    # Newest-first ordering
    assert res_30m["matches"][0]["card_id"] == "S1-05"
    assert res_30m["matches"][1]["card_id"] == "S1-01"

    res_today = cns_recall.search_cards_index(repo, touched_today=True)
    today_ids = {m["card_id"] for m in res_today["matches"]}
    assert {"S1-01", "S1-03", "S1-05"}.issubset(today_ids)
    assert "S1-04" not in today_ids


def test_get_today_activity_groups_privacy_and_v4_fields(tmp_path: Path) -> None:
    repo = tmp_path / "today_repo"
    pub_ep = _make_epic(repo, "specs/EPIC_001_PUB", private=False)
    priv_ep = _make_epic(repo, "internal/private/EPIC_999_PRV", private=True)
    _write_file(
        repo / "cns" / "cns_repo_config.yaml",
        "schema_version: 1\nrepo_id: today-test\nstreams:\n  - id: priv\n    kind: epics\n    path: internal/private\n    private: true\n",
    )

    now_utc = datetime.now(timezone.utc)
    iso_5m = (now_utc - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    iso_15m = (now_utc - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    iso_25m = (now_utc - timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
    iso_old = (now_utc - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")

    _make_card(
        pub_ep,
        "S1-01",
        title="Active claimed task",
        status="in_progress",
        agent="worker-alpha",
        author="nova",
        updated=iso_5m,
        reads_paths=["framework/cns_recall.py"],
        owns_paths=["framework/knowledge.py"],
        hold=True,
        awaiting="owner",
    )
    _make_card(
        pub_ep,
        "S1-02",
        title="Completed today task",
        status="done",
        updated=iso_15m,
        acceptance="<What 'done' means for this card, checkably.>",
    )
    _make_card(
        pub_ep,
        "S1-03",
        title="Newly filed todo today",
        status="todo",
        updated=iso_25m,
    )
    _make_card(
        pub_ep,
        "S1-04",
        title="Old stale card",
        status="in_progress",
        agent="worker-old",
        updated=iso_old,
    )
    _make_card(
        pub_ep,
        "S1-05",
        title="Private card in public epic",
        status="done",
        updated=iso_5m,
        visibility="private",
    )
    _make_card(
        priv_ep,
        "S1-01",
        title="Secret private epic task",
        status="done",
        updated=iso_5m,
    )

    # Cold build + warm <100ms query with exclude_private=True
    cns_recall.get_today_activity(repo, exclude_private=True)
    res_pub = cns_recall.get_today_activity(repo, exclude_private=True)
    assert res_pub["ok"] is True
    assert res_pub["elapsed_ms"] < 100.0
    assert res_pub["index_mode"] == "disk"
    assert [m["card_id"] for m in res_pub["claimed_active"]] == ["S1-01"]
    assert [m["card_id"] for m in res_pub["completed_today"]] == ["S1-02"]
    assert [m["card_id"] for m in res_pub["updated_or_filed_today"]] == ["S1-03"]
    assert [m["card_id"] for m in res_pub["items"]] == ["S1-01", "S1-02", "S1-03"]
    assert res_pub["indexed_cards"] == 4  # excludes S1-05 and EPIC_999_PRV/S1-01

    # Verify Schema v4 fields surfaced
    c1 = res_pub["claimed_active"][0]
    assert c1["claimed_by"] == "worker-alpha"
    assert c1["held"] is True
    assert c1["awaiting"] == "owner"
    assert c1["reads_paths"] == ["framework/cns_recall.py"]
    assert c1["acceptance_present"] is True
    assert c1["author"] == "nova"

    c2 = res_pub["completed_today"][0]
    assert c2["acceptance_present"] is False

    # Zero private leaks in formatted CLI output
    txt = cns_recall.format_today_activity_text(res_pub)
    assert "EPIC_999_PRV" not in txt
    assert "Secret private epic task" not in txt
    assert "S1-05" not in txt

    # With exclude_private=False, private items appear
    res_all = cns_recall.get_today_activity(repo, exclude_private=False)
    assert res_all["counts"]["total"] == 5


def test_with_card_index_fast_ro_avoids_rw_open_when_fresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "ro_fast_repo"
    ep = _make_epic(repo)
    _make_card(ep, "S1-01", title="Freshness check card", status="todo", updated="2026-12-16")

    # Initial build writes on-disk index
    first = cns_recall.search_cards_index(repo)
    assert first["index_mode"] == "disk"

    # Subsequent fresh read MUST succeed via mode=ro without calling _open_recall_db(..., create=True)
    def _fail_rw_open(*args, **kwargs):
        raise AssertionError("_open_recall_db should not be called when card_index is already fresh")

    monkeypatch.setattr(cns_recall, "_open_recall_db", _fail_rw_open)
    warm = cns_recall.search_cards_index(repo, query="Freshness")
    assert warm["index_mode"] == "disk"
    assert [m["card_id"] for m in warm["matches"]] == ["S1-01"]

    warm_today = cns_recall.get_today_activity(repo, since="7d")
    assert warm_today["index_mode"] == "disk"
    assert len(warm_today["items"]) == 1
