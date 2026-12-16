"""Tests for SwarmCNS v2.3.0 GraphRAG 0.20 decay floor and privacy-partitioned Hebbian path strengthening (S2-03)."""

from __future__ import annotations

import ast
import itertools
import math
import os
from pathlib import Path
import site
import sqlite3
import sys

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
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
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
    (ep_dir / "_cns" / "work").mkdir(parents=True, exist_ok=True)
    priv_line = "visibility: private\nprivate: true\n" if private else ""
    _write_file(
        ep_dir / "_cns" / "EPIC.md",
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
    supports: list[str] | None = None,
    governs: list[str] | None = None,
) -> Path:
    meta: dict[str, object] = {
        "id": card_id,
        "title": title,
        "stage": stage,
        "status": status,
        "depends_on": depends_on or [],
        "owns_paths": [],
        "created_by": "owner",
        "updated": updated,
    }
    if visibility is not None:
        meta["visibility"] = visibility
    if supports:
        meta["supports"] = supports
    if governs:
        meta["governs"] = governs
    fm = yaml.safe_dump(meta, sort_keys=False)
    return _write_file(
        ep_dir / "_cns" / "work" / f"{card_id}.md",
        f"---\n{fm}---\n\n# {card_id} — {title}\n\n{body}\n",
    )


def test_hebbian_constants_exports_and_import_hygiene() -> None:
    assert cns_recall.DEFAULT_DECAY_FLOOR == 0.20
    assert cns_recall.DEFAULT_HEBBIAN_HALF_LIFE_DAYS == 90.0
    assert cns_recall.DEFAULT_HEBBIAN_GAIN == 0.25
    assert cns_recall.DEFAULT_HEBBIAN_MAX_BOOST == 2.0
    assert cns_recall.HEBBIAN_REINFORCEMENT_DECISIONS == (
        "deny_static_export",
        "deny_disabled",
        "deny_readonly_db",
        "deny_private_under_public_query",
        "write_private_table",
        "write_public_table",
    )

    for sym in (
        "DEFAULT_DECAY_FLOOR",
        "DEFAULT_HEBBIAN_HALF_LIFE_DAYS",
        "DEFAULT_HEBBIAN_GAIN",
        "DEFAULT_HEBBIAN_MAX_BOOST",
        "HEBBIAN_REINFORCEMENT_DECISIONS",
        "evaluate_hebbian_reinforcement_gate",
        "compute_hebbian_edge_boost",
    ):
        assert sym in cns_recall.__all__

    # Verify pure stdlib + no shell=True + no banned network libraries
    src_path = FRAMEWORK / "cns_recall.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    banned = {"numpy", "chromadb", "faiss", "requests", "httpx", "aiohttp", "urllib3"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                    assert kw.value.value is not True


def test_evaluate_hebbian_reinforcement_gate_all_32_states() -> None:
    seen_decisions: set[str] = set()
    state_count = 0

    for is_static, reinforce_en, excl_priv, edge_priv, db_rw in itertools.product(
        [False, True], repeat=5
    ):
        state_count += 1
        decision = cns_recall.evaluate_hebbian_reinforcement_gate(
            is_static,
            reinforce_en,
            excl_priv,
            edge_priv,
            db_rw,
        )
        # Also verify keyword invocation matches positional invocation identically
        kw_decision = cns_recall.evaluate_hebbian_reinforcement_gate(
            is_static_export=is_static,
            reinforce_enabled=reinforce_en,
            exclude_private=excl_priv,
            edge_touches_private=edge_priv,
            db_writable=db_rw,
        )
        assert decision == kw_decision
        assert decision in cns_recall.HEBBIAN_REINFORCEMENT_DECISIONS

        if is_static:
            expected = "deny_static_export"
        elif not reinforce_en:
            expected = "deny_disabled"
        elif not db_rw:
            expected = "deny_readonly_db"
        elif excl_priv and edge_priv:
            expected = "deny_private_under_public_query"
        elif edge_priv:
            expected = "write_private_table"
        else:
            expected = "write_public_table"

        assert decision == expected
        seen_decisions.add(decision)

    assert state_count == 32
    assert seen_decisions == set(cns_recall.HEBBIAN_REINFORCEMENT_DECISIONS)


def test_decay_floor_unit_and_query_recall(tmp_path: Path) -> None:
    now_epoch = 1_800_000_000.0
    old_365d_epoch = now_epoch - 365.0 * 86400.0
    recent_10d_epoch = now_epoch - 10.0 * 86400.0

    # Without a floor, exp(-ln(2) * 365 / 45) ~= 0.00362; with 0.20 floor it stays at 0.20
    dec_old = cns_recall._compute_decay(
        kind="card",
        status="done",
        standing=0,
        updated_epoch=old_365d_epoch,
        now_epoch=now_epoch,
        half_life_days=45.0,
        no_decay=False,
    )
    assert dec_old == pytest.approx(0.20, abs=1e-9)

    # Recent shipped item (> 0.20) preserves exponential value
    dec_recent = cns_recall._compute_decay(
        kind="card",
        status="done",
        standing=0,
        updated_epoch=recent_10d_epoch,
        now_epoch=now_epoch,
        half_life_days=45.0,
        no_decay=False,
    )
    assert dec_recent == pytest.approx(math.exp(-math.log(2.0) * 10.0 / 45.0), rel=1e-9)
    assert dec_recent > 0.20

    # Standing decisions, active cards, and no_decay=True stay strictly at 1.0
    assert (
        cns_recall._compute_decay(
            kind="decision",
            status="adopted",
            standing=1,
            updated_epoch=old_365d_epoch,
            now_epoch=now_epoch,
            half_life_days=45.0,
            no_decay=False,
        )
        == 1.0
    )
    for active_status in ("todo", "in_progress", "blocked"):
        assert (
            cns_recall._compute_decay(
                kind="card",
                status=active_status,
                standing=0,
                updated_epoch=old_365d_epoch,
                now_epoch=now_epoch,
                half_life_days=45.0,
                no_decay=False,
            )
            == 1.0
        )
    assert (
        cns_recall._compute_decay(
            kind="card",
            status="done",
            standing=0,
            updated_epoch=old_365d_epoch,
            now_epoch=now_epoch,
            half_life_days=45.0,
            no_decay=True,
        )
        == 1.0
    )

    # Custom decay_floor bounds clamp cleanly
    assert (
        cns_recall._compute_decay(
            kind="card",
            status="done",
            standing=0,
            updated_epoch=old_365d_epoch,
            now_epoch=now_epoch,
            half_life_days=45.0,
            no_decay=False,
            decay_floor=0.0,
        )
        < 0.01
    )
    assert (
        cns_recall._compute_decay(
            kind="card",
            status="done",
            standing=0,
            updated_epoch=old_365d_epoch,
            now_epoch=now_epoch,
            half_life_days=45.0,
            no_decay=False,
            decay_floor=1.5,
        )
        == 1.0
    )

    # End-to-end query_recall with 365+ day old shipped card + standing decision + active cards
    repo = tmp_path / "decay_repo"
    ep = _make_epic(repo, "specs/EPIC_010_DEC")
    _write_file(
        ep / "_cns" / "DECISIONS.md",
        "# Decisions\n\n## D-20240101-01 — Eternal Floor Test\n- **status:** adopted\n"
        "- **date:** 2024-01-01\n- **standing:** true\n- **decision:** decayfloor_probe eternal decision.\n",
    )
    _make_card(ep, "S2-01", title="Ancient Done", body="decayfloor_probe shipped", status="done", updated="2024-01-01")
    _make_card(ep, "S2-02", title="Ancient Todo", body="decayfloor_probe active todo", status="todo", updated="2024-01-01")
    _make_card(ep, "S2-03", title="Ancient WIP", body="decayfloor_probe active wip", status="in_progress", updated="2024-01-01")
    _make_card(ep, "S2-04", title="Ancient Blocked", body="decayfloor_probe blocked", status="blocked", updated="2024-01-01")

    res = cns_recall.query_recall(repo, "decayfloor_probe", no_decay=False)
    assert res["meta"]["decay_floor"] == pytest.approx(0.20)
    by_id = {a["card_id"]: a for a in res["anchors"]}
    assert by_id["S2-01"]["decay"] == pytest.approx(0.20, abs=1e-9)
    assert by_id["S2-02"]["decay"] == 1.0
    assert by_id["S2-03"]["decay"] == 1.0
    assert by_id["S2-04"]["decay"] == 1.0
    assert by_id["D-20240101-01"]["decay"] == 1.0

    res_custom = cns_recall.query_recall(repo, "decayfloor_probe", no_decay=False, decay_floor=0.35, refresh=False)
    assert res_custom["meta"]["decay_floor"] == pytest.approx(0.35)
    by_id_custom = {a["card_id"]: a for a in res_custom["anchors"]}
    assert by_id_custom["S2-01"]["decay"] == pytest.approx(0.35, abs=1e-9)

    res_nd = cns_recall.query_recall(repo, "decayfloor_probe", no_decay=True, refresh=False)
    assert all(a["decay"] == 1.0 for a in res_nd["anchors"])


def test_compute_hebbian_edge_boost_saturation_and_relaxation() -> None:
    t0 = 1_800_000_000.0

    dec0, b0 = cns_recall.compute_hebbian_edge_boost(0.0, last_traversed_epoch=t0, now_epoch=t0)
    assert dec0 == 0.0
    assert b0 == 1.0

    dec1, b1 = cns_recall.compute_hebbian_edge_boost(1.0, last_traversed_epoch=t0, now_epoch=t0)
    assert dec1 == 1.0
    assert b1 == pytest.approx(1.0 + 0.25 * math.log1p(1.0), rel=1e-9)

    # Logarithmic saturation caps cleanly at 2.0
    _dec_hi, b_hi = cns_recall.compute_hebbian_edge_boost(500.0, last_traversed_epoch=t0, now_epoch=t0)
    assert b_hi == 2.0

    # 90-day half-life halves effective hits and reduces boost
    dec_90, b_90 = cns_recall.compute_hebbian_edge_boost(
        10.0, last_traversed_epoch=t0, now_epoch=t0 + 90.0 * 86400.0
    )
    assert dec_90 == pytest.approx(5.0, rel=1e-9)
    assert b_90 == pytest.approx(1.0 + 0.25 * math.log1p(5.0), rel=1e-9)

    # 360-day relaxation (4 half-lives -> 1/16th hits) decays boost smoothly toward 1.0
    dec_360, b_360 = cns_recall.compute_hebbian_edge_boost(
        10.0, last_traversed_epoch=t0, now_epoch=t0 + 360.0 * 86400.0
    )
    assert dec_360 == pytest.approx(10.0 / 16.0, rel=1e-9)
    assert 1.0 < b_360 < b_90


def test_hebbian_strengthening_twin_ranking_saturation_and_time_decay(tmp_path: Path) -> None:
    repo = tmp_path / "hebbian_twin_repo"
    ep = _make_epic(repo, "specs/EPIC_020_HEB")

    # Symmetric diamond around hub S2-01:
    # S2-02 (left twin) <-[governs]-- S2-04 (left warmup leaf)
    # S2-03 (right twin) <-[governs]-- S2-05 (right twin leaf)
    _make_card(ep, "S2-01", title="Hub Anchor", body="hub_crystal_omega central node")
    _make_card(ep, "S2-02", title="Twin Alpha", body="symmetric left neighbor", supports=["S2-01"])
    _make_card(ep, "S2-03", title="Twin Beta", body="symmetric right neighbor", supports=["S2-01"])
    _make_card(ep, "S2-04", title="Left Leaf", body="left_warmup_signal_xyz", governs=["S2-02"])
    _make_card(ep, "S2-05", title="Right Leaf", body="right_idle_signal_zzz", governs=["S2-03"])

    # Baseline query: both twins start with identical PPR and total scores
    base_res = cns_recall.query_recall(
        repo, "hub_crystal_omega", graph_weight=0.8, no_decay=True, reinforce=False
    )
    base_by_id = {a["card_id"]: a for a in base_res["anchors"]}
    assert base_res["meta"]["reinforce_enabled"] is False
    assert base_res["meta"]["hebbian_edges_boosted"] == 0
    assert base_res["meta"]["hebbian_edges_reinforced"] == 0
    assert base_by_id["S2-02"]["ppr_score"] == pytest.approx(base_by_id["S2-03"]["ppr_score"], rel=1e-9)
    assert base_by_id["S2-02"]["score"] == pytest.approx(base_by_id["S2-03"]["score"], rel=1e-9)

    # Traverse left bridge path (S2-04 -> S2-02 -> S2-01) repeatedly via utility-confirmed follow-up:
    # Unvisited neighbor_paths record exposures without self-reinforcing until opened/confirmed.
    for _ in range(4):
        warm = cns_recall.query_recall(
            repo, "left_warmup_signal_xyz", graph_weight=0.0, refresh=False, reinforce=True
        )
        assert warm["meta"]["reinforce_enabled"] is True
        assert warm["meta"]["hebbian_edges_reinforced"] == 0
        assert warm["meta"]["hebbian_neighbor_exposures_recorded"] >= 2
        conf = cns_recall.confirm_hebbian_followup(
            repo,
            epic_id="EPIC_020_HEB",
            card_ids=["S2-01"],
            signal_kind="followup_open",
            exclude_private=True,
        )
        assert conf["hebbian_edges_reinforced"] >= 2

    # Now hub query boosts S2-02 above unreinforced twin S2-03
    boosted_res = cns_recall.query_recall(
        repo, "hub_crystal_omega", graph_weight=0.8, no_decay=True, refresh=False, reinforce=False
    )
    boosted_by_id = {a["card_id"]: a for a in boosted_res["anchors"]}
    assert boosted_res["meta"]["hebbian_edges_boosted"] >= 1
    assert boosted_by_id["S2-02"]["ppr_score"] > boosted_by_id["S2-03"]["ppr_score"]
    assert boosted_by_id["S2-02"]["score"] > boosted_by_id["S2-03"]["score"]
    anchor_order = [a["card_id"] for a in boosted_res["anchors"]]
    assert anchor_order.index("S2-02") < anchor_order.index("S2-03")

    # Saturate at <= 2.0 after many confirmed traversals
    for _ in range(70):
        cns_recall.query_recall(
            repo, "left_warmup_signal_xyz", graph_weight=0.0, refresh=False, reinforce=True
        )
        cns_recall.confirm_hebbian_followup(
            repo,
            epic_id="EPIC_020_HEB",
            card_ids=["S2-01"],
            signal_kind="followup_open",
            exclude_private=True,
        )
    db_path = cns_recall.recall_index_path(repo)
    con = sqlite3.connect(str(db_path))
    row_pub = con.execute(
        "SELECT hits, weight_boost, last_traversed_epoch FROM edge_reinforcement_public "
        "WHERE src_id = 'card:EPIC_020_HEB/S2-02' AND dst_id = 'card:EPIC_020_HEB/S2-01' AND rel = 'supports'"
    ).fetchone()
    priv_cnt = con.execute("SELECT COUNT(*) FROM edge_reinforcement_private").fetchone()[0]
    con.close()
    assert row_pub is not None
    assert float(row_pub[0]) > 60.0
    assert float(row_pub[1]) == pytest.approx(2.0, abs=1e-9)
    assert priv_cnt == 0

    sat_res = cns_recall.query_recall(
        repo, "hub_crystal_omega", graph_weight=0.8, no_decay=True, refresh=False, reinforce=False
    )
    sat_ppr = {a["card_id"]: a["ppr_score"] for a in sat_res["anchors"]}["S2-02"]

    # Simulate 90 days and 360 days elapsed: boost and PPR advantage relax back toward baseline
    con = sqlite3.connect(str(db_path))
    con.execute(
        "UPDATE edge_reinforcement_public SET last_traversed_epoch = last_traversed_epoch - ?",
        (90.0 * 86400.0,),
    )
    con.commit()
    con.close()
    res_90d = cns_recall.query_recall(
        repo, "hub_crystal_omega", graph_weight=0.8, no_decay=True, refresh=False, reinforce=False
    )
    ppr_90d = {a["card_id"]: a["ppr_score"] for a in res_90d["anchors"]}["S2-02"]
    assert ppr_90d < sat_ppr

    con = sqlite3.connect(str(db_path))
    con.execute(
        "UPDATE edge_reinforcement_public SET last_traversed_epoch = last_traversed_epoch - ?",
        (270.0 * 86400.0,),
    )
    con.commit()
    con.close()
    res_360d = cns_recall.query_recall(
        repo, "hub_crystal_omega", graph_weight=0.8, no_decay=True, refresh=False, reinforce=False
    )
    ppr_360d = {a["card_id"]: a["ppr_score"] for a in res_360d["anchors"]}["S2-02"]
    assert base_by_id["S2-02"]["ppr_score"] < ppr_360d < ppr_90d


def test_reinforce_disabled_static_export_and_readonly_db_fail_safe(tmp_path: Path) -> None:
    repo = tmp_path / "ro_hebbian_repo"
    ep = _make_epic(repo, "specs/EPIC_030_RO")
    _make_card(ep, "S2-01", title="Seed One", body="ro_probe_token alpha")
    _make_card(ep, "S2-02", title="Linked Two", body="linked neighbor", depends_on=["S2-01"])

    cns_recall.build_or_refresh_recall_index(repo)

    # 1. reinforce=False performs zero reinforcement writes
    res_no_reinf = cns_recall.query_recall(repo, "ro_probe_token", reinforce=False, refresh=False)
    assert res_no_reinf["meta"]["reinforce_enabled"] is False
    assert res_no_reinf["meta"]["hebbian_edges_reinforced"] == 0
    assert len(res_no_reinf["bridges"]) >= 1

    db_path = cns_recall.recall_index_path(repo)
    con = sqlite3.connect(str(db_path))
    assert con.execute("SELECT COUNT(*) FROM edge_reinforcement_public").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM edge_reinforcement_private").fetchone()[0] == 0
    con.close()

    # 2. is_static_export=True performs zero writes and returns empty bridges
    res_static = cns_recall.query_recall(repo, "ro_probe_token", is_static_export=True, reinforce=True, refresh=False)
    assert res_static["meta"]["hebbian_edges_reinforced"] == 0
    assert res_static["bridges"] == []

    # 3. Read-only SQLite file (0o444) fails safe cleanly without crashing reads
    db_path.chmod(0o444)
    try:
        res_ro = cns_recall.query_recall(repo, "ro_probe_token", reinforce=True, refresh=False)
        assert res_ro["meta"]["total_hits"] >= 1
        assert len(res_ro["bridges"]) >= 1
        assert res_ro["meta"]["hebbian_edges_reinforced"] == 0
    finally:
        db_path.chmod(0o600)

    # 4. Additive migration safety: pre-v2.3.0 v2 DB missing reinforcement/exposure tables still works on refresh=False
    con = sqlite3.connect(str(db_path))
    con.execute("DROP TABLE edge_reinforcement_public")
    con.execute("DROP TABLE edge_reinforcement_private")
    con.execute("DROP TABLE IF EXISTS recall_recent_exposures_public")
    con.execute("DROP TABLE IF EXISTS recall_recent_exposures_private")
    con.commit()
    con.close()

    res_migrated = cns_recall.query_recall(repo, "ro_probe_token", reinforce=True, refresh=False)
    assert res_migrated["meta"]["hebbian_neighbor_exposures_recorded"] >= 1
    conf_migrated = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_030_RO",
        card_ids=["S2-02"],
        signal_kind="followup_open",
        exclude_private=True,
    )
    assert conf_migrated["hebbian_edges_reinforced"] >= 1
    con = sqlite3.connect(str(db_path))
    assert con.execute("SELECT COUNT(*) FROM edge_reinforcement_public").fetchone()[0] >= 1
    con.close()


def test_priv06_strict_anti_side_channel_isolation(tmp_path: Path) -> None:
    repo = tmp_path / "priv06_hebbian_repo"
    ep = _make_epic(repo, "specs/EPIC_040_PRIV")

    # Public subgraph + cross-boundary private bridge
    _make_card(ep, "S2-01", title="Public Anchor", body="pub_baseline_token central")
    _make_card(ep, "S2-02", title="Public Twin A", body="public twin alpha", supports=["S2-01"])
    _make_card(ep, "S2-03", title="Public Twin B", body="public twin beta", supports=["S2-01"])
    _make_card(
        ep,
        "S2-04",
        title="Private Node X",
        body="private_secret_token_999 hidden link",
        visibility="private",
        depends_on=["S2-02"],
        supports=["S2-01"],
    )
    _make_card(
        ep,
        "S2-05",
        title="Private Node Y",
        body="private_secret_token_999 second hidden",
        visibility="private",
        depends_on=["S2-04"],
    )

    cns_recall.build_or_refresh_recall_index(repo)

    # Baseline public query (with reinforce=False so public baseline is unmutated)
    pub_before = cns_recall.query_recall(
        repo, "pub_baseline_token", exclude_private=True, graph_weight=0.8, no_decay=True, reinforce=False, refresh=False
    )
    baseline_scores = [(a["card_id"], a["ppr_score"], a["score"]) for a in pub_before["anchors"]]
    assert all(cid not in ("S2-04", "S2-05") for cid, _, _ in baseline_scores)

    # Traverse private edges repeatedly under exclude_private=False
    for _ in range(6):
        priv_res = cns_recall.query_recall(
            repo,
            "private_secret_token_999",
            exclude_private=False,
            graph_weight=0.8,
            no_decay=True,
            reinforce=True,
            refresh=False,
        )
        assert priv_res["meta"]["hebbian_edges_reinforced"] >= 1

    # Verify private traversals wrote ONLY to edge_reinforcement_private / recall_recent_exposures_private
    # and ZERO rows to public reinforcement or public exposure tables
    db_path = cns_recall.recall_index_path(repo)
    con = sqlite3.connect(str(db_path))
    pub_rows = con.execute("SELECT COUNT(*) FROM edge_reinforcement_public").fetchone()[0]
    priv_rows = con.execute("SELECT COUNT(*) FROM edge_reinforcement_private").fetchone()[0]
    pub_exp = con.execute("SELECT COUNT(*) FROM recall_recent_exposures_public").fetchone()[0]
    priv_exp = con.execute("SELECT COUNT(*) FROM recall_recent_exposures_private").fetchone()[0]
    con.close()
    assert pub_rows == 0
    assert pub_exp == 0
    assert priv_rows >= 1
    assert priv_exp >= 1

    # Subsequent public query MUST produce bit-identical scores and zero Hebbian boosts
    pub_after = cns_recall.query_recall(
        repo, "pub_baseline_token", exclude_private=True, graph_weight=0.8, no_decay=True, reinforce=False, refresh=False
    )
    after_scores = [(a["card_id"], a["ppr_score"], a["score"]) for a in pub_after["anchors"]]
    assert pub_after["meta"]["hebbian_edges_boosted"] == 0
    assert after_scores == baseline_scores


def test_priv06_monotonic_edge_privacy_when_public_and_private_bridges_share_edge(
    tmp_path: Path,
) -> None:
    """P1-2 regression: a local query with a public anchor hitting BOTH a public bridge and a private
    bridge over a shared public edge MUST NOT downgrade edge privacy or write to edge_reinforcement_public."""
    repo = tmp_path / "priv06_monotonic_repo"
    ep = _make_epic(repo, "specs/EPIC_041_MONO")

    _make_card(ep, "S2-01", title="Public Root", body="shared_anchor_mono root")
    _make_card(ep, "S2-02", title="Public Mid", body="midway hub", depends_on=["S2-01"])
    _make_card(ep, "S2-03", title="Public Leaf", body="public leaf", depends_on=["S2-02"])
    _make_card(
        ep,
        "S2-04",
        title="Private Leaf",
        body="confidential branch",
        visibility="private",
        depends_on=["S2-02"],
    )

    cns_recall.build_or_refresh_recall_index(repo)

    pub_before = cns_recall.query_recall(
        repo, "shared_anchor_mono", exclude_private=True, graph_weight=0.8, no_decay=True, reinforce=False, refresh=False
    )
    baseline = [(a["card_id"], a["ppr_score"], a["score"]) for a in pub_before["anchors"]]

    # Local query with exclude_private=False hits public anchor S2-01, exposes S2-01<->S2-02 into BOTH
    # public S2-03 and private S2-04. Because a bridge is private, ALL recorded exposures and confirmed
    # reinforcements must stay strictly in the private partition (zero public rows).
    local_res = cns_recall.query_recall(
        repo, "shared_anchor_mono", exclude_private=False, graph_weight=0.8, no_decay=True, reinforce=True, refresh=False
    )
    assert any(br.get("visibility_decision") == "allow_private_local" for br in local_res["bridges"])
    assert local_res["meta"]["hebbian_neighbor_exposures_recorded"] >= 1
    conf_local = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_041_MONO",
        card_ids=["S2-03", "S2-04"],
        signal_kind="followup_open",
        exclude_private=False,
    )
    assert conf_local["hebbian_edges_reinforced"] >= 1

    db_path = cns_recall.recall_index_path(repo)
    con = sqlite3.connect(str(db_path))
    pub_rows = con.execute("SELECT COUNT(*) FROM edge_reinforcement_public").fetchone()[0]
    priv_rows = con.execute("SELECT COUNT(*) FROM edge_reinforcement_private").fetchone()[0]
    pub_exp_rows = con.execute("SELECT COUNT(*) FROM recall_recent_exposures_public").fetchone()[0]
    con.close()
    assert pub_rows == 0
    assert pub_exp_rows == 0
    assert priv_rows >= 1

    pub_after = cns_recall.query_recall(
        repo, "shared_anchor_mono", exclude_private=True, graph_weight=0.8, no_decay=True, reinforce=False, refresh=False
    )
    assert [(a["card_id"], a["ppr_score"], a["score"]) for a in pub_after["anchors"]] == baseline
