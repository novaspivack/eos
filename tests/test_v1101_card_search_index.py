"""Regression tests for the v1.10.1 SQLite-backed card & epic search index (``epic.py find``)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import site
import sqlite3
import sys
import time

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
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_epic(
    repo: Path,
    rel: str,
    *,
    status: str = "active",
    title: str | None = None,
    private: bool = False,
) -> Path:
    ep = repo / rel
    (ep / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    priv = "private: true\nvisibility: private\n" if private else ""
    _write(
        ep / "_eos" / "EPIC.md",
        f"---\nid: {ep.name}\ntitle: \"{title or ep.name + ' title'}\"\nstatus: {status}\n{priv}---\n\n# {ep.name}\n",
    )
    return ep


def _make_card(
    ep: Path,
    card_id: str,
    *,
    title: str,
    body: str = "",
    status: str = "todo",
    stage: str = "S1",
    **extra: object,
) -> Path:
    meta: dict[str, object] = {"id": card_id, "title": title, "stage": stage, "status": status, "owner": "owner"}
    meta.update(extra)
    fm = yaml.safe_dump(meta, sort_keys=False)
    return _write(ep / "_eos" / "work" / f"{card_id}.md", f"---\n{fm}---\n\n# {card_id}\n\n{body}\n")


def _uids(res: dict) -> set[str]:
    return {m["uid"] for m in res["matches"]}


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    ep = _make_epic(r, "specs/EPIC_001_AAA")
    _make_card(ep, "S1-01", title="Alpha ingestion pipeline", body="parses upload manifests", tags=["ingest", "alpha"])
    _make_card(ep, "S1-02", title="Beta cache layer", status="in_progress", agent="agent-7", tags=["cache"])
    _make_card(ep, "S1-03", title="Gamma shipped feature", status="done")
    _make_card(ep, "S1-04", title="Delta parked idea", status="deferred")
    _make_card(
        ep,
        "BUG-01",
        title="Crash on empty manifest",
        stage="BUG",
        kind="bug",
        severity="P0",
        tags=["bug", "ingest"],
        stream="triage",
        fast_filed=True,
    )
    _make_card(ep, "BUG-02", title="Cosmetic glitch in footer", stage="BUG", kind="bug", severity="P3", status="blocked")
    ep2 = _make_epic(r, "specs/EPIC_002_BBB", title="Second Epic")
    _make_card(ep2, "S1-01", title="Zeta ingestion retries", owner="reviewer", tags=["ingest"])
    done_ep = _make_epic(r, "specs/EPIC_003_CCC", status="complete", title="Finished Epic")
    _make_card(done_ep, "S1-01", title="Omega finished work", status="done")
    return r


def test_structured_filters(repo: Path) -> None:
    def find(**kw: object) -> dict:
        return cns_recall.search_cards_index(repo, **kw)  # type: ignore[arg-type]

    assert _uids(find(status="open")) == {
        "EPIC_001_AAA/S1-01",
        "EPIC_001_AAA/S1-02",
        "EPIC_001_AAA/BUG-01",
        "EPIC_001_AAA/BUG-02",
        "EPIC_002_BBB/S1-01",
    }
    assert _uids(find(status="done")) == {"EPIC_001_AAA/S1-03", "EPIC_003_CCC/S1-01"}
    assert _uids(find(status="todo,deferred")) == {
        "EPIC_001_AAA/S1-01",
        "EPIC_001_AAA/S1-04",
        "EPIC_001_AAA/BUG-01",
        "EPIC_002_BBB/S1-01",
    }
    assert _uids(find(severity="P0")) == {"EPIC_001_AAA/BUG-01"}
    assert _uids(find(severity="p3", status="open")) == {"EPIC_001_AAA/BUG-02"}
    assert _uids(find(kind="bug")) == {"EPIC_001_AAA/BUG-01", "EPIC_001_AAA/BUG-02"}
    assert _uids(find(tag="ingest")) == {"EPIC_001_AAA/S1-01", "EPIC_001_AAA/BUG-01", "EPIC_002_BBB/S1-01"}
    assert _uids(find(tag="#cache")) == {"EPIC_001_AAA/S1-02"}
    assert _uids(find(owner="reviewer")) == {"EPIC_002_BBB/S1-01"}
    assert _uids(find(owner="agent-7")) == {"EPIC_001_AAA/S1-02"}
    assert _uids(find(fast_filed=True)) == {"EPIC_001_AAA/BUG-01"}
    assert _uids(find(stream="triage")) == {"EPIC_001_AAA/BUG-01"}
    assert len(find(epic="EPIC_002_BBB")["matches"]) == 1
    assert len(find(epic="EPIC_001")["matches"]) == 6  # ID prefix
    assert len(find(epic="specs/EPIC_001_AAA")["matches"]) == 6  # directory
    res = find(status="open", severity="P0", kind="bug", tag="ingest", fast_filed=True)
    assert _uids(res) == {"EPIC_001_AAA/BUG-01"}
    only = res["matches"][0]
    assert only["path"] == "specs/EPIC_001_AAA/_eos/work/BUG-01.md"
    assert only["fast_filed"] is True and only["severity"] == "P0" and only["kind"] == "bug"
    assert only["tags"] == ["bug", "ingest"]
    assert res["indexed_cards"] == 8
    assert {"elapsed_ms", "index_mode", "matches", "indexed_cards"} <= set(res)


def test_bug_kind_is_derived_for_untyped_bug_cards(tmp_path: Path) -> None:
    r = tmp_path / "repo"
    ep = _make_epic(r, "specs/EPIC_001_AAA")
    _make_card(ep, "BUG-07", title="legacy bug without kind", stage="BUG", tags=["bug", "P1"])
    res = cns_recall.search_cards_index(r, kind="bug")
    assert _uids(res) == {"EPIC_001_AAA/BUG-07"}
    assert res["matches"][0]["severity"] == "P1"


def test_status_and_severity_validation(repo: Path) -> None:
    assert cns_recall.normalize_card_status_filter("open") == ["todo", "in_progress", "blocked"]
    assert cns_recall.normalize_card_status_filter("open,done") == ["todo", "in_progress", "blocked", "done"]
    assert cns_recall.normalize_card_status_filter(None) is None
    with pytest.raises(ValueError, match="unknown card status"):
        cns_recall.search_cards_index(repo, status="wip")
    with pytest.raises(ValueError, match="unknown severity"):
        cns_recall.search_cards_index(repo, severity="P9")
    with pytest.raises(ValueError, match="no searchable terms"):
        cns_recall.search_cards_index(repo, query='"" () *')


def test_fulltext_query_combined_with_structured_filters(repo: Path) -> None:
    res = cns_recall.search_cards_index(repo, query="ingestion")
    # porter stemming: "ingestion" also matches the `ingest` tag of BUG-01
    assert _uids(res) == {"EPIC_001_AAA/S1-01", "EPIC_002_BBB/S1-01", "EPIC_001_AAA/BUG-01"}
    assert all("score" in m for m in res["matches"])

    res = cns_recall.search_cards_index(repo, query="ingestion", epic="EPIC_002_BBB")
    assert _uids(res) == {"EPIC_002_BBB/S1-01"}

    # body text, tag, and card-id tokens are searchable; all terms must match
    assert _uids(cns_recall.search_cards_index(repo, query="upload manifests")) == {"EPIC_001_AAA/S1-01"}
    assert _uids(cns_recall.search_cards_index(repo, query="upload crash")) == set()
    assert _uids(cns_recall.search_cards_index(repo, query="BUG-01")) == {"EPIC_001_AAA/BUG-01"}
    assert _uids(cns_recall.search_cards_index(repo, query="manifest", severity="P0")) == {"EPIC_001_AAA/BUG-01"}
    assert _uids(cns_recall.search_cards_index(repo, query="manifest", severity="P3")) == set()
    # prefix matching and hostile FTS syntax never raise
    assert "EPIC_001_AAA/S1-02" in _uids(cns_recall.search_cards_index(repo, query="cach"))
    assert cns_recall.search_cards_index(repo, query='ingest" OR (NEAR AND *')["matches"] is not None


def test_epics_index_mode(repo: Path) -> None:
    res = cns_recall.list_epics_index(repo)
    by_id = {e["epic_id"]: e for e in res["epics"]}
    assert set(by_id) == {"EPIC_001_AAA", "EPIC_002_BBB"}  # complete epic hidden by default
    aaa = by_id["EPIC_001_AAA"]
    assert aaa["epic_dir"] == "specs/EPIC_001_AAA"
    assert aaa["status"] == "active" and aaa["title"] == "EPIC_001_AAA title"
    assert (aaa["todo"], aaa["in_progress"], aaa["blocked"], aaa["done"], aaa["total"]) == (2, 1, 1, 1, 6)
    assert aaa["open"] == 4
    assert by_id["EPIC_002_BBB"]["title"] == "Second Epic"
    assert res["indexed_cards"] == 8 and res["indexed_epics"] == 3

    allp = cns_recall.list_epics_index(repo, include_complete=True)
    assert {e["epic_id"] for e in allp["epics"]} == {"EPIC_001_AAA", "EPIC_002_BBB", "EPIC_003_CCC"}
    only_complete = cns_recall.list_epics_index(repo, status="complete")
    assert [e["epic_id"] for e in only_complete["epics"]] == ["EPIC_003_CCC"]
    text = cns_recall.format_epic_index_text(res)
    assert "EPIC_001_AAA" in text and "4/6" in text and "EPIC_003_CCC" not in text


def test_cli_find_aliases_epics_and_cross_repo(
    repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)  # the searched repo is NOT the cwd repo

    for alias in ("find", "search", "cards"):
        assert epic_mod.main([alias, "--repo", str(repo), "--status", "open", "--severity", "p0", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert [m["uid"] for m in payload["matches"]] == ["EPIC_001_AAA/BUG-01"]
        assert payload["indexed_cards"] == 8
        assert isinstance(payload["elapsed_ms"], (int, float))
        for key in ("uid", "path", "status", "severity", "kind", "title", "fast_filed", "owner", "tags"):
            assert key in payload["matches"][0]

    assert epic_mod.main(["find", "ingestion", "--repo", str(repo), "--epic", "EPIC_002_BBB"]) == 0
    out = capsys.readouterr().out
    assert "EPIC_002_BBB/S1-01" in out and "EPIC_001_AAA" not in out and "1 match(es)" in out

    assert epic_mod.main(["find", "--repo", str(repo), "--epics", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert {e["epic_id"] for e in payload["epics"]} == {"EPIC_001_AAA", "EPIC_002_BBB"}
    assert epic_mod.main(["find", "--repo", str(repo), "--all-epics", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["epics"]) == 3

    # the searched repo got its index; the cwd repo was never indexed
    assert cns_recall.recall_index_path(repo).is_file()
    assert not (elsewhere / ".eos-local").exists()

    assert epic_mod.main(["find", "--repo", str(repo), "--status", "wip"]) != 0
    assert epic_mod.main(["find", "--repo", str(tmp_path / "missing")]) != 0


def test_incremental_refresh_and_pruning(repo: Path) -> None:
    first = cns_recall.search_cards_index(repo)
    assert first["refresh"]["cards_parsed"] == 8

    warm = cns_recall.search_cards_index(repo)
    assert warm["refresh"]["cards_parsed"] == 0 and warm["refresh"]["cards_removed"] == 0
    assert warm["indexed_cards"] == 8

    card = repo / "specs/EPIC_001_AAA/_eos/work/S1-03.md"
    text = card.read_text(encoding="utf-8").replace("Gamma shipped feature", "Gamma renamed feature")
    card.write_text(text, encoding="utf-8")
    st = card.stat()
    os.utime(card, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    res = cns_recall.search_cards_index(repo, query="renamed")
    assert res["refresh"]["cards_parsed"] == 1
    assert _uids(res) == {"EPIC_001_AAA/S1-03"}
    assert _uids(cns_recall.search_cards_index(repo, query="shipped")) == set()  # stale FTS row replaced

    (repo / "specs/EPIC_001_AAA/_eos/work/S1-04.md").unlink()
    res = cns_recall.search_cards_index(repo, query="parked")
    assert res["refresh"]["cards_removed"] == 1 and res["matches"] == []
    assert res["indexed_cards"] == 7
    aaa = {e["epic_id"]: e for e in cns_recall.list_epics_index(repo)["epics"]}["EPIC_001_AAA"]
    assert aaa["total"] == 5  # per-epic counts follow the prune

    _make_card(repo / "specs/EPIC_001_AAA", "S1-09", title="Freshly added card")
    res = cns_recall.search_cards_index(repo, query="freshly")
    assert _uids(res) == {"EPIC_001_AAA/S1-09"} and res["refresh"]["cards_parsed"] == 1

    shutil.rmtree(repo / "specs/EPIC_002_BBB")
    res = cns_recall.search_cards_index(repo)
    assert "EPIC_002_BBB/S1-01" not in _uids(res)
    assert res["refresh"]["epics_removed"] == 1
    assert {e["epic_id"] for e in cns_recall.list_epics_index(repo)["epics"]} == {"EPIC_001_AAA"}

    # forced rebuild is idempotent
    rebuilt = cns_recall.search_cards_index(repo, force_refresh=True)
    assert rebuilt["indexed_cards"] == res["indexed_cards"]


def test_invalid_cards_are_reported_not_reparsed_every_query(repo: Path) -> None:
    _write(repo / "specs/EPIC_001_AAA/_eos/work/NOTES.md", "no front matter here\n")
    first = cns_recall.search_cards_index(repo)
    assert first["skipped_invalid"] == 1 and first["indexed_cards"] == 8
    again = cns_recall.search_cards_index(repo)
    assert again["refresh"]["cards_parsed"] == 0 and again["skipped_invalid"] == 1
    assert "1 card file(s) with invalid front matter" in cns_recall.format_card_search_text(again)


def test_priv06_exclude_private_isolation(repo: Path) -> None:
    priv_ep = _make_epic(repo, "specs/EPIC_009_PRV", private=True, title="Quiet Private Epic")
    _make_card(priv_ep, "S1-01", title="Zorblax confidential roadmap", body="zorblax launch plan", severity="P0")
    _make_card(
        repo / "specs/EPIC_001_AAA",
        "S1-10",
        title="Public epic but private card zorblax",
        visibility="private",
        severity="P0",
    )

    everything = cns_recall.search_cards_index(repo, query="zorblax")
    assert _uids(everything) == {"EPIC_009_PRV/S1-01", "EPIC_001_AAA/S1-10"}
    assert all(m["private"] for m in everything["matches"])

    safe = cns_recall.search_cards_index(repo, query="zorblax", exclude_private=True)
    assert safe["matches"] == [] and "zorblax" not in json.dumps(safe["matches"]).lower()
    for kw in ({"severity": "P0"}, {"status": "open"}, {}):
        res = cns_recall.search_cards_index(repo, exclude_private=True, limit=100, **kw)
        assert not {u for u in _uids(res) if u.startswith("EPIC_009_PRV") or u.endswith("/S1-10")}
        assert all(not m["private"] for m in res["matches"])
    assert cns_recall.search_cards_index(repo, exclude_private=True)["indexed_cards"] == 8
    assert cns_recall.search_cards_index(repo)["indexed_cards"] == 10

    epics_all = {e["epic_id"]: e for e in cns_recall.list_epics_index(repo)["epics"]}
    assert epics_all["EPIC_009_PRV"]["private"] is True
    safe_epics = cns_recall.list_epics_index(repo, exclude_private=True)
    assert "EPIC_009_PRV" not in {e["epic_id"] for e in safe_epics["epics"]}
    assert "Quiet Private Epic" not in json.dumps(safe_epics)
    assert safe_epics["indexed_epics"] == 3

    # private rows live only in the private FTS partition
    con = sqlite3.connect(str(cns_recall.recall_index_path(repo)))
    try:
        pub = con.execute("SELECT COUNT(*) FROM card_fts_public WHERE card_fts_public MATCH 'zorblax'").fetchone()[0]
        priv = con.execute("SELECT COUNT(*) FROM card_fts_private WHERE card_fts_private MATCH 'zorblax'").fetchone()[0]
    finally:
        con.close()
    assert (pub, priv) == (0, 2)


def test_privacy_policy_change_reclassifies_existing_index(repo: Path) -> None:
    ep = repo / "specs/EPIC_001_AAA"
    _make_card(ep, "S1-20", title="Secret-tagged vendor note quuxify", tags=["vendorsecret"])
    assert _uids(cns_recall.search_cards_index(repo, query="quuxify", exclude_private=True)) == {"EPIC_001_AAA/S1-20"}

    policy = repo / ".eos-local" / "privacy_policy.yaml"
    _write(policy, yaml.safe_dump({"force_private_tags": ["vendorsecret"]}))
    res = cns_recall.search_cards_index(repo, query="quuxify", exclude_private=True)
    assert res["matches"] == []
    assert res["refresh"]["privacy_config_changed"] is True
    assert [m["private"] for m in cns_recall.search_cards_index(repo, query="quuxify")["matches"]] == [True]


def test_epic_md_privacy_flip_reclassifies_cards(repo: Path) -> None:
    ep = repo / "specs/EPIC_002_BBB"
    assert "EPIC_002_BBB/S1-01" in _uids(cns_recall.search_cards_index(repo, exclude_private=True))
    md = ep / "_eos" / "EPIC.md"
    md.write_text(md.read_text(encoding="utf-8").replace("status: active", "status: active\nprivate: true"), encoding="utf-8")
    st = md.stat()
    os.utime(md, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    res = cns_recall.search_cards_index(repo, exclude_private=True)
    assert "EPIC_002_BBB/S1-01" not in _uids(res)
    assert "EPIC_002_BBB" not in {e["epic_id"] for e in cns_recall.list_epics_index(repo, exclude_private=True)["epics"]}


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), reason="needs POSIX non-root perms")
def test_read_only_repo_falls_back_to_memory_index(repo: Path) -> None:
    mode_before = repo.stat().st_mode & 0o777
    os.chmod(repo, 0o555)
    try:
        res = cns_recall.search_cards_index(repo, status="open", severity="P0")
        assert _uids(res) == {"EPIC_001_AAA/BUG-01"}
        assert res["index_mode"] == "memory"
        assert res["fallback_reason"]
        assert "in-memory index" in cns_recall.format_card_search_text(res)
        assert not (repo / ".cns-local").exists()
        assert {e["epic_id"] for e in cns_recall.list_epics_index(repo)["epics"]} == {"EPIC_001_AAA", "EPIC_002_BBB"}
    finally:
        os.chmod(repo, mode_before)


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), reason="needs POSIX non-root perms")
def test_read_only_existing_local_dir_falls_back_to_memory_index(repo: Path) -> None:
    cns_recall.search_cards_index(repo)  # creates .cns-local on a writable repo
    local = repo / ".cns-local"
    os.chmod(local, 0o500)
    os.chmod(cns_recall.recall_index_path(repo), 0o400)
    try:
        _make_card(repo / "specs/EPIC_001_AAA", "S1-30", title="Added while index is read-only")
        res = cns_recall.search_cards_index(repo, query="read-only")
        assert _uids(res) == {"EPIC_001_AAA/S1-30"}  # live data, not the stale on-disk index
        assert res["index_mode"] == "memory"
    finally:
        os.chmod(local, 0o700)
        os.chmod(cns_recall.recall_index_path(repo), 0o600)


def test_index_coexists_with_recall_tables_and_upgrades_in_place(repo: Path) -> None:
    cns_recall.build_or_refresh_recall_index(repo)
    con = sqlite3.connect(str(cns_recall.recall_index_path(repo)))
    docs_before = con.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
    assert "card_index" not in {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    con.close()

    cns_recall.search_cards_index(repo)
    con = sqlite3.connect(str(cns_recall.recall_index_path(repo)))
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
        assert {"docs", "fts_public", "card_index", "epic_index", "card_fts_public", "card_fts_private"} <= names
        assert con.execute("SELECT COUNT(*) FROM docs").fetchone()[0] == docs_before
        assert con.execute("SELECT value FROM recall_meta WHERE key='schema_version'").fetchone()[0] == "2"
        assert con.execute("SELECT value FROM card_index_meta WHERE key='schema_version'").fetchone()[0] == (
            cns_recall.CARD_INDEX_SCHEMA_VERSION
        )
        # simulate an older card-index schema: it is rebuilt without disturbing recall data
        con.execute("UPDATE card_index_meta SET value = '0' WHERE key = 'schema_version'")
        con.execute("DELETE FROM card_index")
        con.commit()
    finally:
        con.close()
    res = cns_recall.search_cards_index(repo)
    assert res["indexed_cards"] == 8 and res["refresh"]["cards_parsed"] == 8
    recall = cns_recall.query_recall(repo, "ingestion", exclude_private=False)
    assert recall["anchors"]


def test_recall_refresh_does_not_clobber_card_index(repo: Path) -> None:
    cns_recall.search_cards_index(repo)
    cns_recall.build_or_refresh_recall_index(repo, force=True)
    res = cns_recall.search_cards_index(repo)
    assert res["indexed_cards"] == 8 and res["refresh"]["cards_parsed"] == 0


def test_scale_30_plus_epics_warm_query_is_fast(tmp_path: Path) -> None:
    r = tmp_path / "big"
    for e in range(1, 41):
        ep = _make_epic(r, f"specs/EPIC_{e:03d}_S{e % 10}{e // 10}")
        for c in range(1, 13):
            _make_card(
                ep,
                f"S1-{c:02d}",
                title=f"Scale card {e}-{c} widget",
                body="lorem ipsum " * 20,
                status="todo" if c % 3 else "done",
                severity="P1" if c == 1 else None,
                tags=["scale", f"t{c}"],
            )
    cold = cns_recall.search_cards_index(r, status="open")
    assert cold["indexed_cards"] == 480 and cold["refresh"]["cards_parsed"] == 480

    best = min(
        cns_recall.search_cards_index(r, query="widget", status="open", severity="P1", limit=50)["elapsed_ms"]
        for _ in range(5)
    )
    warm = cns_recall.search_cards_index(r, query="widget", status="open", severity="P1", limit=50)
    assert warm["refresh"]["cards_parsed"] == 0
    assert len(warm["matches"]) == 40
    assert best < 1000.0, f"warm find took {best}ms (target <100ms; generous CI bound 1000ms)"
    t0 = time.perf_counter()
    cns_recall.list_epics_index(r)
    assert (time.perf_counter() - t0) < 1.0


def test_exclude_private_does_not_leak_mixed_epic_or_refresh_counts(repo: Path) -> None:
    ep = repo / "specs/EPIC_001_AAA"
    _make_card(ep, "S1-90", title="Private card inside public epic", visibility="local_private", status="todo")
    # Also add an invalid/malformed card inside the private stream
    priv_ep = _make_epic(repo, ".eos-local/private/EPIC_PRIV_01", title="Private stream")
    _write(priv_ep / "_eos/work/BROKEN-01.md", "not valid front matter at all")

    pub_epics = cns_recall.list_epics_index(repo, exclude_private=True)
    aaa = next(e for e in pub_epics["epics"] if e["epic_id"] == "EPIC_001_AAA")
    all_epics = cns_recall.list_epics_index(repo, exclude_private=False)
    aaa_all = next(e for e in all_epics["epics"] if e["epic_id"] == "EPIC_001_AAA")
    # Public view must NOT count the local_private card inside EPIC_001_AAA
    assert aaa["total"] == aaa_all["total"] - 1
    assert aaa["open"] == aaa_all["open"] - 1
    assert "epics_scanned" not in pub_epics["refresh"]
    assert "cards_scanned" not in pub_epics["refresh"]

    pub_search = cns_recall.search_cards_index(repo, exclude_private=True)
    assert pub_search["skipped_invalid"] == 0
    assert "epics_scanned" not in pub_search["refresh"]
    assert "cards_scanned" not in pub_search["refresh"]


def test_configured_public_stream_outside_specs_is_indexed(tmp_path: Path) -> None:
    r = tmp_path / "custom_stream_repo"
    _write(
        r / "eos/cns_repo_config.yaml",
        yaml.safe_dump(
            {
                "streams": [
                    {"id": "docs_stream", "label": "Docs Stream", "path": "custom_work/EPIC_010_DOC", "visibility": "public"},
                ]
            }
        ),
    )
    ep = _make_epic(r, "custom_work/EPIC_010_DOC", title="External Custom Public Stream")
    _make_card(ep, "S1-01", title="Indexed outside specs dir", severity="P1")

    res = cns_recall.search_cards_index(r, query="outside specs")
    assert _uids(res) == {"EPIC_010_DOC/S1-01"}
    epics = cns_recall.list_epics_index(r)
    assert any(e["epic_id"] == "EPIC_010_DOC" for e in epics["epics"])


def test_legacy_eos_config_edit_invalidates_card_index_scope(tmp_path: Path) -> None:
    r = tmp_path / "legacy_cfg_scope_repo"
    ep0 = _make_epic(r, "specs/EPIC_001_BAS", title="Base Epic")
    _make_card(ep0, "S1-01", title="Base card")

    # Warm index before legacy eos_repo_config.yaml registers an external stream
    warm = cns_recall.search_cards_index(r)
    assert _uids(warm) == {"EPIC_001_BAS/S1-01"}

    # Add external stream via legacy eos/eos_repo_config.yaml -> cfg_sig must invalidate cached scope_json
    ep_ext = _make_epic(r, "ext_work/EPIC_020_EXT", title="External Legacy Stream")
    _make_card(ep_ext, "S2-01", title="Discovered after legacy config edit", severity="P1")
    _write(
        r / "eos/eos_repo_config.yaml",
        yaml.safe_dump(
            {
                "streams": [
                    {"id": "ext_stream", "label": "Ext Stream", "path": "ext_work/EPIC_020_EXT", "visibility": "public"},
                ]
            }
        ),
    )

    after = cns_recall.search_cards_index(r, query="legacy config edit")
    assert _uids(after) == {"EPIC_020_EXT/S2-01"}


