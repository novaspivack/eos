"""Comprehensive tests for EOS v1.9.0 O(N) Large-Graph Weighted Semantic GraphRAG (S2-01c)."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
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


def _write_file(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_epic(repo_root: Path, rel_epic: str = "specs/EPIC_001_TEST", *, private: bool = False) -> Path:
    ep_dir = repo_root / rel_epic
    (ep_dir / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    priv_line = "visibility: private\nprivate: true\n" if private else ""
    _write_file(
        ep_dir / "_eos" / "EPIC.md",
        f"---\nid: {ep_dir.name}\nstatus: active\n{priv_line}---\n\n# {ep_dir.name}\n",
    )
    return ep_dir


def _make_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str,
    body: str,
    status: str = "todo",
    stage: str = "S2",
    updated: str = "2026-12-09",
    visibility: str | None = None,
    depends_on: list[str] | None = None,
    owns_paths: list[str] | None = None,
    supersedes: list[str] | None = None,
    superseded_by: list[str] | None = None,
    supports: list[str] | None = None,
    derives_from: list[str] | None = None,
    refutes: list[str] | None = None,
    contradicts: list[str] | None = None,
    governs: list[str] | None = None,
) -> Path:
    meta: dict[str, object] = {
        "id": card_id,
        "title": title,
        "stage": stage,
        "status": status,
        "depends_on": depends_on or [],
        "owns_paths": owns_paths or [],
        "created_by": "owner",
        "updated": updated,
    }
    if visibility is not None:
        meta["visibility"] = visibility
    for key, val in (
        ("supersedes", supersedes),
        ("superseded_by", superseded_by),
        ("supports", supports),
        ("derives_from", derives_from),
        ("refutes", refutes),
        ("contradicts", contradicts),
        ("governs", governs),
    ):
        if val:
            meta[key] = val
    fm = yaml.safe_dump(meta, sort_keys=False)
    return _write_file(ep_dir / "_eos" / "work" / f"{card_id}.md", f"---\n{fm}---\n\n# {card_id} — {title}\n\n{body}\n")


def test_schema_v2_constants_and_zero_modules_imports() -> None:
    assert cns_recall.SCHEMA_VERSION == 2
    assert cns_recall.RECALL_SCHEMA_VERSION == 2

    src_path = FRAMEWORK / "cns_recall.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    modules_dir = ROOT / "modules"
    mod_names = {p.name for p in modules_dir.iterdir() if p.is_dir()} if modules_dir.is_dir() else set()
    banned = {"numpy", "chromadb", "faiss", "requests", "httpx", "aiohttp", "urllib3"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                assert top != "modules" and top not in mod_names, f"Forbidden module import: {alias.name}"
                assert top not in banned
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".", 1)[0]
            assert top != "modules" and top not in mod_names, f"Forbidden module from-import: {node.module}"
            assert top not in banned
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in ("epic_lock", "board_lock", "results_ledger_lock")
            elif isinstance(node.func, ast.Attribute):
                assert node.func.attr not in ("epic_lock", "board_lock", "results_ledger_lock")
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                    assert kw.value.value is not True


def test_v1_to_v2_migration_doc_chunks_and_edge_indexes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    ep = _make_epic(repo, "specs/EPIC_010_MIG")
    long_body = ("Intro paragraph.\n\n" + ("padding filler text. " * 60) + "\n\n## Deep Section\n\nneedle_chunk_token_xyz lives here.\n")
    _make_card(ep, "S2-01", title="Chunked Card", body=long_body)
    _make_card(ep, "S2-02", title="Target Card", body="dependency target", depends_on=["S2-01"])

    # Create a legacy v1 SQLite database lacking doc_chunks and idx_edges_src
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    db_path = cns_recall.recall_index_path(repo)
    con = sqlite3.connect(str(db_path))
    con.executescript(
        """
        CREATE TABLE docs (
            doc_id TEXT PRIMARY KEY, kind TEXT, epic_id TEXT, card_id TEXT,
            status TEXT, visibility TEXT, is_private INTEGER, standing INTEGER,
            updated_epoch REAL, rel_path TEXT, mtime_ns INTEGER, sha256 TEXT,
            title TEXT, body TEXT, tokens_meta TEXT
        );
        CREATE TABLE doc_meta (doc_id TEXT PRIMARY KEY, meta_json TEXT);
        CREATE VIRTUAL TABLE fts_public USING fts5(doc_id UNINDEXED, title, body, tokens_meta);
        CREATE VIRTUAL TABLE fts_private USING fts5(doc_id UNINDEXED, title, body, tokens_meta);
        CREATE TABLE edges (src_id TEXT, dst_id TEXT, rel TEXT, weight REAL, PRIMARY KEY (src_id, dst_id, rel));
        CREATE INDEX idx_edges_dst ON edges(dst_id, src_id);
        CREATE TABLE doc_vectors (doc_id TEXT, model TEXT, sha256 TEXT, vec BLOB, PRIMARY KEY (doc_id, model));
        CREATE TABLE recall_meta (key TEXT PRIMARY KEY, value TEXT);
        INSERT INTO recall_meta(key, value) VALUES ('schema_version', '1');
        """
    )
    con.commit()
    con.close()

    # Even query_recall(refresh=False) auto-migrates v1 -> v2 cleanly
    res = cns_recall.query_recall(repo, "needle_chunk_token_xyz", refresh=False)
    assert res["meta"]["schema_version"] == 2
    assert any(a["card_id"] == "S2-01" for a in res["anchors"])

    con2 = sqlite3.connect(str(db_path))
    objs = {
        str(r[0])
        for r in con2.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'index')").fetchall()
    }
    ver = con2.execute("SELECT value FROM recall_meta WHERE key='schema_version'").fetchone()
    chunk_cnt = con2.execute("SELECT COUNT(*) FROM doc_chunks WHERE doc_id='card:EPIC_010_MIG/S2-01'").fetchone()[0]
    con2.close()

    assert ver is not None and ver[0] == "2"
    assert "doc_chunks" in objs
    assert "doc_chunks_private" in objs
    assert "idx_edges_src" in objs
    assert "idx_edges_dst" in objs
    assert chunk_cnt >= 2


def test_5000_node_on_path_bucket_scaling_and_ppr_benchmark(tmp_path: Path) -> None:
    repo = tmp_path / "big_repo"
    ep = _make_epic(repo, "specs/EPIC_500_SCL")
    work_dir = ep / "_eos" / "work"

    # Write 5,000 cards cleanly: all share tests/ directory prefix (would be 12.5M edges under O(N^2)!)
    for idx in range(5000):
        cid = f"S2-{idx + 1:04d}"
        deps_line = f"depends_on:\n  - S2-{idx:04d}\n" if idx > 0 and idx % 5 == 0 else "depends_on: []\n"
        extra_body = "scale_needle_target_999" if idx in (10, 11) else f"module component {idx}"
        content = (
            "---\n"
            f"id: {cid}\n"
            f"title: \"Scale card {idx}\"\n"
            "stage: S2\n"
            "status: todo\n"
            f"{deps_line}"
            "owns_paths:\n"
            f"  - tests/test_mod_{idx:04d}.py\n"
            "updated: \"2026-12-09\"\n"
            "---\n\n"
            f"# {cid} — Scale card {idx}\n\n{extra_body}\n"
        )
        (work_dir / f"{cid}.md").write_text(content, encoding="utf-8")

    t0 = time.monotonic()
    summary = cns_recall.build_or_refresh_recall_index(repo)
    index_elapsed = time.monotonic() - t0

    t1 = time.monotonic()
    res = cns_recall.query_recall(repo, "scale_needle_target_999", refresh=False, graph_weight=0.4)
    query_elapsed = time.monotonic() - t1

    assert summary["total_docs"] == 5000
    assert summary["schema_version"] == 2
    # Strictly O(N) edge count (bounded bucket fan-out prevents O(N^2) ~12.5M blowup)
    assert summary["edge_count"] < 40000
    budget_s = 25.0 if (os.environ.get("CI") or os.environ.get("PYTEST_XDIST_WORKER")) else 10.0
    assert index_elapsed + query_elapsed < budget_s, (
        f"5k benchmark too slow: idx={index_elapsed:.2f}s q={query_elapsed:.2f}s (budget={budget_s}s)"
    )
    assert any(a["card_id"] in ("S2-0011", "S2-0012") for a in res["anchors"])


def test_pre_redirection_privacy_blocks_private_supersedes_and_ppr(tmp_path: Path) -> None:
    repo = tmp_path / "priv_redir_repo"
    ep = _make_epic(repo, "specs/EPIC_020_PRV")

    # Public card A <- superseded by Private card B <- superseded by Public card C
    _make_card(ep, "S2-01", title="Public Legacy A", body="prism_token legacy alpha", status="superseded")
    _make_card(
        ep,
        "S2-02",
        title="Private Bridge Head B",
        body="SECRET_PRIVATE_HEAD_XYZ middle",
        visibility="private",
        supersedes=["S2-01"],
        governs=["S2-01"],
    )
    _make_card(
        ep,
        "S2-03",
        title="Public Terminal C via Private B",
        body="clean terminal destination",
        supersedes=["S2-02"],
    )

    # Pure public supersession chain: D(pub) <- E(pub) <- F(pub)
    _make_card(ep, "S2-04", title="Public Old D", body="helios_chain old design", status="superseded")
    _make_card(ep, "S2-05", title="Public Mid E", body="intermediate design", supersedes=["S2-04"], status="superseded")
    _make_card(ep, "S2-06", title="Public Live Head F", body="current live architecture", supersedes=["S2-05"], status="done")

    # Cycle test: G <-> H (never loops infinitely)
    _make_card(ep, "S2-07", title="Cycle G", body="cyclos_probe node g", supersedes=["S2-08"])
    _make_card(ep, "S2-08", title="Cycle H", body="cyclos_probe node h", supersedes=["S2-07"])

    # 1. Public query on prism_token MUST NOT redirect to S2-02 (private) or jump via S2-02 to S2-03
    res_pub = cns_recall.query_recall(repo, "prism_token", exclude_private=True)
    pub_ids = {a["card_id"] for a in res_pub["anchors"]}
    assert "S2-01" in pub_ids
    assert "S2-02" not in pub_ids
    assert "S2-03" not in pub_ids
    blob_pub = json.dumps(res_pub)
    assert "S2-02" not in blob_pub
    assert "SECRET_PRIVATE_HEAD_XYZ" not in blob_pub

    # 2. Local private query (exclude_private=False) CAN follow the full chain to S2-03
    res_priv = cns_recall.query_recall(repo, "prism_token", exclude_private=False)
    priv_ids = {a["card_id"] for a in res_priv["anchors"]}
    assert "S2-03" in priv_ids
    assert "S2-01" not in priv_ids

    # 3. Pure public chain redirects S2-04 -> S2-06 (live terminal head)
    res_chain = cns_recall.query_recall(repo, "helios_chain", exclude_private=True)
    chain_ids = [a["card_id"] for a in res_chain["anchors"]]
    assert "S2-06" in chain_ids
    assert "S2-04" not in chain_ids
    head_hit = next(a for a in res_chain["anchors"] if a["card_id"] == "S2-06")
    assert "card:EPIC_020_PRV/S2-04" in head_hit["redirected_from"]

    # 4. Cycle terminates safely
    res_cyc = cns_recall.query_recall(repo, "cyclos_probe", exclude_private=True)
    assert len(res_cyc["anchors"]) >= 1


def test_results_ledger_salience_and_tombstoned_by_rollback(tmp_path: Path) -> None:
    repo = tmp_path / "salience_repo"
    ep = _make_epic(repo, "specs/EPIC_030_SAL")

    for cid in ("S2-01", "S2-02", "S2-03", "S2-04"):
        _make_card(ep, cid, title=f"Salience Candidate {cid}", body="salience_probe_token uniform content", status="done")

    # Write both .cns-local/results_ledger.json and .cns-local/results_ledger.jsonl
    local_dir = repo / ".cns-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    (local_dir / "results_ledger.json").write_text(
        json.dumps(
            {
                "version": 1,
                "entries": [
                    {"seq": 1, "outcome": "win", "card_uid": "EPIC_030_SAL/S2-01", "is_private": False},
                    {"seq": 2, "outcome": "loss", "card_uid": "EPIC_030_SAL/S2-03", "is_private": False},
                ],
            }
        ),
        encoding="utf-8",
    )
    # S2-04 had an earlier win, then a rollback tombstone in results_ledger.jsonl
    (local_dir / "results_ledger.jsonl").write_text(
        "\n".join(
            [
                json.dumps({"seq": 3, "outcome": "win", "card_uid": "EPIC_030_SAL/S2-04", "status": "tombstoned_by_rollback"}),
                json.dumps({"seq": 4, "outcome": "win", "card_uid": "EPIC_030_SAL/S2-02", "is_private": True}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    res = cns_recall.query_recall(repo, "salience_probe_token", exclude_private=True, no_decay=True)
    order = [a["card_id"] for a in res["anchors"]]
    by_id = {a["card_id"]: a for a in res["anchors"]}

    # S2-01 (win) > S2-02 (neutral; private win ignored) > S2-03 (loss) > S2-04 (tombstoned_by_rollback)
    assert order == ["S2-01", "S2-02", "S2-03", "S2-04"]
    assert by_id["S2-01"]["salience"] > 1.0
    assert by_id["S2-02"]["salience"] == 1.0
    assert by_id["S2-03"]["salience"] < 1.0
    assert by_id["S2-04"]["tombstoned_by_rollback"] is True
    assert by_id["S2-04"]["salience"] < by_id["S2-03"]["salience"]
    assert "[rolled_back]" in cns_recall.format_recall_text(res)


def test_ppr_relation_weights_contradicts_refutes_and_graph_weight_blending(tmp_path: Path) -> None:
    repo = tmp_path / "graph_repo"
    ep = _make_epic(repo, "specs/EPIC_040_GRP")

    _make_card(
        ep,
        "S2-01",
        title="Seed Anchor Card",
        body="anchor_crystal_xyz primary mechanism",
        owns_paths=["framework/common_file.py"],
    )
    _make_card(
        ep,
        "S2-02",
        title="Governing Rule Card",
        body="architectural policy invariant without seed token",
        governs=["S2-01"],
    )
    _make_card(
        ep,
        "S2-03",
        title="Supporting Evidence Card",
        body="supporting benchmark data without seed token",
        supports=["S2-01"],
    )
    _make_card(
        ep,
        "S2-04",
        title="Owns-Paths Sibling Card",
        body="sibling file note without seed token",
        owns_paths=["framework/common_file.py"],
    )
    _make_card(
        ep,
        "S2-05",
        title="Contradicting Card",
        body="alternative incompatible claim",
        contradicts=["S2-01"],
    )
    _make_card(
        ep,
        "S2-06",
        title="Refuting Card",
        body="counterexample proof",
        refutes=["S2-01"],
    )
    _make_card(
        ep,
        "S2-07",
        title="Isolated Weak Card",
        body="anchor_crystal_xyz unrelated isolated footnote",
    )

    cns_recall.build_or_refresh_recall_index(repo)

    # graph_weight = 0.0: purely lexical (zero-lexical S2-02 is absent)
    res_lex = cns_recall.query_recall(repo, "anchor_crystal_xyz", graph_weight=0.0, refresh=False, no_decay=True)
    lex_ids = {a["card_id"] for a in res_lex["anchors"]}
    assert lex_ids == {"S2-01", "S2-07"}
    assert res_lex["meta"]["graph_weight"] == 0.0

    # graph_weight = 0.8: PPR surfaces S2-02 (governs) > S2-03 (supports) > S2-04 (owns_paths)
    res_graph = cns_recall.query_recall(repo, "anchor_crystal_xyz", graph_weight=0.8, refresh=False, no_decay=True)
    by_id = {a["card_id"]: a for a in res_graph["anchors"]}
    assert res_graph["meta"]["graph_weight"] == 0.8
    assert 1 <= res_graph["meta"]["ppr_iters"] <= 15
    assert "S2-02" in by_id
    assert "S2-03" in by_id
    assert by_id["S2-02"]["ppr_score"] > by_id["S2-03"]["ppr_score"] > by_id["S2-04"]["ppr_score"]

    # Contradicts & refutes metadata surfaced explicitly on S2-01 and in meta
    seed_hit = by_id["S2-01"]
    assert seed_hit["is_contested"] is True
    assert seed_hit["is_refuted"] is True
    assert "card:EPIC_040_GRP/S2-05" in seed_hit["contradicts"]
    assert "card:EPIC_040_GRP/S2-06" in seed_hit["refuted_by"]
    assert len(res_graph["meta"]["contradictions"]) >= 1
    assert len(res_graph["meta"]["refutations"]) >= 1
    rendered = cns_recall.format_recall_text(res_graph)
    assert "[refuted contested]" in rendered

    # Out-of-bounds graph_weight clamps cleanly
    res_clamp_hi = cns_recall.query_recall(repo, "anchor_crystal_xyz", graph_weight=2.5, refresh=False)
    res_clamp_lo = cns_recall.query_recall(repo, "anchor_crystal_xyz", graph_weight=-1.0, refresh=False)
    assert res_clamp_hi["meta"]["graph_weight"] == 1.0
    assert res_clamp_lo["meta"]["graph_weight"] == 0.0


def test_superseded_by_derives_from_and_symlink_ledger_fail_closed(tmp_path: Path) -> None:
    repo = tmp_path / "rel_repo"
    ep = _make_epic(repo, "specs/EPIC_050_REL")
    _make_card(ep, "S2-01", title="Base Fact", body="derivation_seed_token", owns_paths=["framework/x.py"])
    _make_card(ep, "S2-02", title="Derived Insight", body="derived note", derives_from=["S2-01"])
    _make_card(ep, "S2-03", title="Owns Sibling", body="sibling note", owns_paths=["framework/x.py"])
    _make_card(ep, "S2-04", title="Old Draft", body="superseded_by_probe_token", superseded_by=["S2-05"])
    _make_card(ep, "S2-05", title="Final Draft", body="replacement live doc", status="done")

    res_drv = cns_recall.query_recall(repo, "derivation_seed_token", graph_weight=0.8, no_decay=True)
    by_id = {a["card_id"]: a for a in res_drv["anchors"]}
    assert by_id["S2-02"]["ppr_score"] > by_id["S2-03"]["ppr_score"]

    res_sb = cns_recall.query_recall(repo, "superseded_by_probe_token", refresh=False)
    sb_ids = {a["card_id"] for a in res_sb["anchors"]}
    assert "S2-05" in sb_ids
    assert "S2-04" not in sb_ids

    # Symlinked results_ledger.jsonl fails closed
    outside = tmp_path / "outside.jsonl"
    outside.write_text('{"outcome":"win"}\n', encoding="utf-8")
    (repo / ".cns-local" / "results_ledger.jsonl").symlink_to(outside)
    with pytest.raises(cns_recall.RecallSecurityError):
        cns_recall.query_recall(repo, "derivation_seed_token", refresh=False)


def test_doc_chunks_graceful_table_fallback_when_fts5_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "fallback_repo"
    ep = _make_epic(repo, "specs/EPIC_060_FBK")
    _make_card(ep, "S2-01", title="Fallback Alpha", body="fallback_chunk_probe_abc content")
    _make_card(ep, "S2-02", title="Fallback Private", body="fallback_chunk_probe_abc secret", visibility="private")

    def _force_table_fallback(conn: sqlite3.Connection) -> str:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS doc_chunks (
                doc_id TEXT NOT NULL, chunk_idx INTEGER NOT NULL,
                title TEXT NOT NULL, body TEXT NOT NULL, tokens_meta TEXT NOT NULL,
                PRIMARY KEY (doc_id, chunk_idx)
            );
            CREATE TABLE IF NOT EXISTS doc_chunks_private (
                doc_id TEXT NOT NULL, chunk_idx INTEGER NOT NULL,
                title TEXT NOT NULL, body TEXT NOT NULL, tokens_meta TEXT NOT NULL,
                PRIMARY KEY (doc_id, chunk_idx)
            );
            """
        )
        return "table"

    monkeypatch.setattr(cns_recall, "_create_chunk_tables", _force_table_fallback)
    cns_recall.build_or_refresh_recall_index(repo, force=True)

    res = cns_recall.query_recall(repo, "fallback_chunk_probe_abc", exclude_private=True, refresh=False)
    assert [a["card_id"] for a in res["anchors"]] == ["S2-01"]


def test_graphrag_lazy_refresh_catches_watchlist_internal_stream_and_batches_writes(tmp_path: Path) -> None:
    repo = tmp_path / "refresh_sync_repo"
    ep = _make_epic(repo, "specs/EPIC_061_SYN")
    _make_card(ep, "S1-01", title="Seed Card", body="initial_seed_token_alpha")
    watchlist = repo / "notes" / "WATCHLIST.md"
    watchlist.parent.mkdir(parents=True, exist_ok=True)
    watchlist.write_text("# Watchlist\n\ninitial_watch_token_one\n", encoding="utf-8")

    # Initial warm build
    res0 = cns_recall.query_recall(repo, "initial_watch_token_one", exclude_private=True)
    assert any(a["kind"] == "watchlist" for a in res0["anchors"])

    # Edit notes/WATCHLIST.md (outside specs/) -> must bust corpus_stat_sig without --rebuild
    watchlist.write_text("# Watchlist\n\nupdated_watch_token_two_xyz\n", encoding="utf-8")
    res1 = cns_recall.query_recall(repo, "updated_watch_token_two_xyz", exclude_private=True)
    assert any(a["kind"] == "watchlist" for a in res1["anchors"])

    # Batch 5 rapid card writes -> single incremental refresh on next read, 0 work on subsequent warm read
    for i in range(2, 7):
        _make_card(ep, f"S1-0{i}", title=f"Batch Card {i}", body=f"batch_wave_token_{i}")
    idx_batch = cns_recall.build_or_refresh_recall_index(repo)
    assert idx_batch["indexed"] == 5 and idx_batch["updated"] == 0
    idx_warm = cns_recall.build_or_refresh_recall_index(repo)
    assert idx_warm["indexed"] == 0 and idx_warm["updated"] == 0

    # Add a legacy-config-declared stream with a nested internal/ subdir -> must bust corpus_stat_sig
    legacy_cfg = repo / "eos" / "eos_repo_config.yaml"
    legacy_cfg.parent.mkdir(parents=True, exist_ok=True)
    nested_note = repo / "custom_streams" / "internal" / "deep_note.md"
    nested_note.parent.mkdir(parents=True, exist_ok=True)
    nested_note.write_text("# Deep Note\n\nnested_internal_stream_token_v221\n", encoding="utf-8")
    legacy_cfg.write_text(
        "streams:\n  - id: deep_notes\n    kind: markdown_dir\n    path: custom_streams\n    private: false\n",
        encoding="utf-8",
    )
    res2 = cns_recall.query_recall(repo, "nested_internal_stream_token_v221", exclude_private=True)
    assert any("deep_note.md" in str(a.get("rel_path") or "") for a in res2["anchors"])

