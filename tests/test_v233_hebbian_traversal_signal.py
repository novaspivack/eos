"""Tests for SwarmCNS v2.3.3 Utility-Confirmed Hebbian GraphRAG Traversal Hardening (EPIC_049_HEB)."""

from __future__ import annotations

import itertools
import json
import os
from pathlib import Path
import random
import site
import sqlite3
import sys
import threading
import time
import urllib.request

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_intake  # noqa: E402
import cns_mcp  # noqa: E402
import cns_recall  # noqa: E402
import cns_site  # noqa: E402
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


def _make_epic(repo_root: Path, rel_epic: str = "specs/EPIC_001_HEB", *, private: bool = False) -> Path:
    ep_dir = repo_root / rel_epic
    (ep_dir / "_cns" / "work").mkdir(parents=True, exist_ok=True)
    priv_line = "visibility: private\nprivate: true\n" if private else ""
    _write_file(
        ep_dir / "_cns" / "EPIC.md",
        f"---\nid: {ep_dir.name}\nstatus: active\n{priv_line}---\n\n# {ep_dir.name}\n",
    )
    _write_file(ep_dir / "_cns" / "DECISIONS.md", "# Decisions\n")
    _write_file(ep_dir / "_cns" / "STATE.md", "# State\n")
    _write_file(ep_dir / "_cns" / "PLAN.md", "# Plan\n")
    return ep_dir


def _make_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str,
    body: str,
    status: str = "todo",
    stage: str = "S1",
    updated: str = "2026-12-16",
    visibility: str | None = None,
    depends_on: list[str] | None = None,
    supports: list[str] | None = None,
    governs: list[str] | None = None,
    decisions: list[str] | None = None,
    spec: list[str] | None = None,
    related: list[str] | None = None,
) -> Path:
    meta: dict[str, object] = {
        "id": card_id,
        "title": title,
        "stage": stage,
        "status": status,
        "lane": "core",
        "gate": "G1",
        "owner": "owner",
        "depends_on": depends_on or [],
        "decisions": decisions or [],
        "spec": spec or [],
        "evidence": [],
        "owns_paths": [],
        "created_by": "owner",
        "created": updated,
        "updated": updated,
    }
    if visibility is not None:
        meta["visibility"] = visibility
    if supports:
        meta["supports"] = supports
    if governs:
        meta["governs"] = governs
    if related:
        meta["related"] = related
    fm = yaml.safe_dump(meta, sort_keys=False)
    return _write_file(
        ep_dir / "_cns" / "work" / f"{card_id}.md",
        f"---\n{fm}---\n\n# {card_id} — {title}\n\n"
        f"## Scope\n\n{body}\n\n"
        f"## Acceptance\n\n- Verified.\n\n"
        f"## Key facts\n\n- Recorded.\n\n"
        f"## History\n\n- {updated}: created.\n\n"
        f"## Remaining\n\n- None.\n",
    )


def _count_table(db_path: Path, table: str) -> int:
    con = sqlite3.connect(str(db_path))
    try:
        return int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    finally:
        con.close()


def test_evaluate_hebbian_signal_gate_all_64_states() -> None:
    assert cns_recall.DEFAULT_HEBBIAN_FOLLOWUP_TTL_SECONDS == 900.0
    assert cns_recall.MAX_HEBBIAN_EXPOSURE_ROWS == 256
    assert cns_recall.HEBBIAN_SIGNAL_KINDS == (
        "anchor_coactivation",
        "neighbor_exposure",
        "followup_open",
        "verified_citation",
    )
    assert cns_recall.HEBBIAN_SIGNAL_DECISIONS == (
        "deny_internal_caller",
        "deny_unconfirmed_neighbor",
        "deny_outside_recall_window",
        "deny_private_under_public_context",
        "reinforce_private",
        "reinforce_public",
    )
    for sym in (
        "DEFAULT_HEBBIAN_FOLLOWUP_TTL_SECONDS",
        "MAX_HEBBIAN_EXPOSURE_ROWS",
        "HEBBIAN_SIGNAL_KINDS",
        "HEBBIAN_SIGNAL_DECISIONS",
        "evaluate_hebbian_signal_gate",
        "confirm_hebbian_followup",
    ):
        assert sym in cns_recall.__all__

    seen: set[str] = set()
    states = 0
    for sig_kind, is_int, in_win, touches_priv, excl_priv in itertools.product(
        cns_recall.HEBBIAN_SIGNAL_KINDS,
        (False, True),
        (False, True),
        (False, True),
        (False, True),
    ):
        states += 1
        dec = cns_recall.evaluate_hebbian_signal_gate(sig_kind, is_int, in_win, touches_priv, excl_priv)
        kw_dec = cns_recall.evaluate_hebbian_signal_gate(
            signal_kind=sig_kind,
            is_internal_anchor_only=is_int,
            within_recall_window=in_win,
            touches_private=touches_priv,
            exclude_private=excl_priv,
        )
        assert dec == kw_dec
        assert dec in cns_recall.HEBBIAN_SIGNAL_DECISIONS
        if is_int:
            assert dec == "deny_internal_caller"
        elif sig_kind == "neighbor_exposure":
            assert dec == "deny_unconfirmed_neighbor"
        elif sig_kind in ("followup_open", "verified_citation") and not in_win:
            assert dec == "deny_outside_recall_window"
        elif excl_priv and touches_priv:
            assert dec == "deny_private_under_public_context"
        elif touches_priv:
            assert dec == "reinforce_private"
        else:
            assert dec == "reinforce_public"
        seen.add(dec)

    assert states == 64
    assert seen == set(cns_recall.HEBBIAN_SIGNAL_DECISIONS)
    # Unknown signal kind fails closed to deny_unconfirmed_neighbor
    assert cns_recall.evaluate_hebbian_signal_gate("bogus_signal", False, True, False, False) == "deny_unconfirmed_neighbor"


def test_anchor_coactivation_reinforces_while_unvisited_neighbors_only_expose(tmp_path: Path) -> None:
    repo = tmp_path / "echo_chamber_repo"
    ep = _make_epic(repo, "specs/EPIC_050_ECH")

    _make_card(ep, "S1-01", title="Anchor A", body="coactive_alpha_token shared concept")
    _make_card(ep, "S1-02", title="Anchor B", body="coactive_alpha_token paired concept", supports=["S1-01"])
    _make_card(ep, "S1-03", title="Unvisited Neighbor", body="completely unrelated topic", depends_on=["S1-01"])

    # Verify BOTH with graph_weight=0.0 AND default PPR expansion (graph_weight=0.35):
    # PPR-expanded S1-03 (lexical_score == 0.0) must NOT spoof anchor co-activation.
    res = cns_recall.query_recall(repo, "coactive_alpha_token", graph_weight=0.35, reinforce=True)
    direct_anchor_ids = {a["card_id"] for a in res["anchors"] if float(a.get("lexical_score") or 0.0) > 0.0}
    assert direct_anchor_ids == {"S1-01", "S1-02"}

    # Anchor-to-anchor bridge (S1-02 --[supports]--> S1-01) reinforces immediately;
    # unvisited neighbor bridge (S1-03 --[depends_on]--> S1-01) records exposure ONLY.
    assert res["meta"]["hebbian_edges_reinforced"] == 1
    assert res["meta"]["hebbian_neighbor_exposures_recorded"] >= 1

    db_path = cns_recall.recall_index_path(repo)
    con = sqlite3.connect(str(db_path))
    reinf_edges = con.execute("SELECT src_id, dst_id, rel, hits FROM edge_reinforcement_public").fetchall()
    exp_rows = con.execute("SELECT target_doc_id, src_id, dst_id, rel FROM recall_recent_exposures_public").fetchall()
    con.close()

    assert reinf_edges == [("card:EPIC_050_ECH/S1-02", "card:EPIC_050_ECH/S1-01", "supports", 1.0)]
    assert ("card:EPIC_050_ECH/S1-03", "card:EPIC_050_ECH/S1-03", "card:EPIC_050_ECH/S1-01", "depends_on") in exp_rows


def test_followup_open_single_use_consumption_and_ttl_expiry(tmp_path: Path) -> None:
    repo = tmp_path / "followup_ttl_repo"
    ep = _make_epic(repo, "specs/EPIC_051_TTL")
    _make_card(ep, "S1-01", title="Query Anchor", body="ttl_probe_signal anchor")
    _make_card(ep, "S1-02", title="Neighbor Opened", body="adjacent note", depends_on=["S1-01"])
    _make_card(ep, "S1-03", title="Neighbor Expired", body="second adjacent note", supports=["S1-01"])

    res = cns_recall.query_recall(repo, "ttl_probe_signal", graph_weight=0.0, reinforce=True)
    assert res["meta"]["hebbian_edges_reinforced"] == 0
    assert res["meta"]["hebbian_neighbor_exposures_recorded"] == 2

    db_path = cns_recall.recall_index_path(repo)
    assert _count_table(db_path, "edge_reinforcement_public") == 0

    # First open of S1-02 within 15m TTL confirms & consumes exposure
    t_now = time.time()
    c1 = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_051_TTL",
        card_ids=["S1-02"],
        signal_kind="followup_open",
        exclude_private=True,
        now_epoch=t_now + 60.0,
    )
    assert c1["hebbian_edges_reinforced"] == 1
    assert c1["confirmed_targets"] == ["card:EPIC_051_TTL/S1-02"]

    # Immediate repeat open of S1-02 is a no-op (single-use consumption prevents spam)
    c2 = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_051_TTL",
        card_ids=["S1-02"],
        signal_kind="followup_open",
        exclude_private=True,
        now_epoch=t_now + 70.0,
    )
    assert c2["hebbian_edges_reinforced"] == 0

    # Opening S1-03 AFTER the 15-minute TTL (901s later) does NOT reinforce
    c_expired = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_051_TTL",
        card_ids=["S1-03"],
        signal_kind="followup_open",
        exclude_private=True,
        now_epoch=t_now + 950.0,
    )
    assert c_expired["hebbian_edges_reinforced"] == 0

    con = sqlite3.connect(str(db_path))
    rows = con.execute("SELECT src_id, dst_id, rel, hits FROM edge_reinforcement_public").fetchall()
    con.close()
    assert rows == [("card:EPIC_051_TTL/S1-02", "card:EPIC_051_TTL/S1-01", "depends_on", 1.0)]


def test_internal_anchor_only_callers_never_reinforce_or_expose(tmp_path: Path) -> None:
    repo = tmp_path / "internal_callers_repo"
    ep = _make_epic(repo, "specs/EPIC_052_INT")
    _make_card(ep, "S1-01", title="Billing Webhook Auth", body="billing_webhook_signature verification")
    _make_card(ep, "S1-02", title="Billing Retry Logic", body="billing_webhook_signature retry", supports=["S1-01"])
    _make_card(ep, "S1-03", title="Billing Ledger", body="settlement accounting", depends_on=["S1-01"])

    cns_recall.build_or_refresh_recall_index(repo)
    db_path = cns_recall.recall_index_path(repo)

    epic_obj = epic_mod.Epic(ep)
    related_ids = epic_mod._suggest_related_card_ids(
        repo,
        epic_obj,
        query_text="billing_webhook_signature",
        self_id="S1-99",
        is_private=False,
        limit=3,
    )
    assert len(related_ids) >= 1
    assert _count_table(db_path, "edge_reinforcement_public") == 0
    assert _count_table(db_path, "edge_reinforcement_private") == 0
    assert _count_table(db_path, "recall_recent_exposures_public") == 0
    assert _count_table(db_path, "recall_recent_exposures_private") == 0


def test_cli_brief_mcp_card_read_dashboard_doc_and_release_confirmations(tmp_path: Path) -> None:
    repo = tmp_path / "surfaces_e2e_repo"
    (repo / ".git").mkdir(parents=True, exist_ok=True)
    ep = _make_epic(repo, "specs/EPIC_053_SRF")
    _make_card(ep, "S1-01", title="Root Signal", body="surface_e2e_token central anchor")
    _make_card(ep, "S1-02", title="Alpha Brief", body="opened via cli brief", depends_on=["S1-01"])
    _make_card(ep, "S1-03", title="Beta MCP", body="opened via mcp read", supports=["S1-01"])
    _make_card(ep, "S1-04", title="Gamma Dashboard", body="opened via dashboard doc", governs=["S1-01"])
    _make_card(
        ep,
        "S1-05",
        title="Release Citation Card",
        body="verified citation on release",
        depends_on=["S1-01"],
        status="in_progress",
    )

    # 1. Recall exposes all 4 neighbor cards (0 immediate reinforcements since only S1-01 matched)
    res = cns_recall.query_recall(repo, "surface_e2e_token", graph_weight=0.0, reinforce=True)
    assert res["meta"]["hebbian_edges_reinforced"] == 0
    assert res["meta"]["hebbian_neighbor_exposures_recorded"] == 4
    db_path = cns_recall.recall_index_path(repo)
    assert _count_table(db_path, "edge_reinforcement_public") == 0

    def _reinforced_edge_set() -> set[tuple[str, str, str]]:
        con = sqlite3.connect(str(db_path))
        try:
            return {(str(r[0]), str(r[1]), str(r[2])) for r in con.execute("SELECT src_id, dst_id, rel FROM edge_reinforcement_public").fetchall()}
        finally:
            con.close()

    # 2. CLI `build_brief` confirms S1-02 -> S1-01
    ep_obj = epic_mod.Epic(ep)
    brief_txt = epic_mod.build_brief(ep_obj, "S1-02", no_recall=False)
    assert "S1-02" in brief_txt
    assert ("card:EPIC_053_SRF/S1-02", "card:EPIC_053_SRF/S1-01", "depends_on") in _reinforced_edge_set()
    assert ("card:EPIC_053_SRF/S1-03", "card:EPIC_053_SRF/S1-01", "supports") not in _reinforced_edge_set()

    # 3. MCP `cns_card_read` confirms S1-03 -> S1-01
    srv = cns_mcp.EosMcpServer(repo_root=repo, profile="core")
    read_res = cns_mcp._tool_card_read(srv, {"epic": "EPIC_053_SRF", "card_id": "S1-03"})
    assert read_res["card_id"] == "S1-03"
    assert ("card:EPIC_053_SRF/S1-03", "card:EPIC_053_SRF/S1-01", "supports") in _reinforced_edge_set()
    assert ("card:EPIC_053_SRF/S1-04", "card:EPIC_053_SRF/S1-01", "governs") not in _reinforced_edge_set()

    # 4. Live Dashboard `GET /api/doc` confirms S1-04 -> S1-01 (while HEAD does NOT)
    httpd = cns_site.create_live_server(
        repo,
        port=0,
        writable=False,
        exclude_private=True,
    )
    port = httpd.server_port
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req_head = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/doc?uid=EPIC_053_SRF/S1-04",
            method="HEAD",
        )
        with opener.open(req_head, timeout=5) as r_head:
            assert r_head.status == 200
        assert ("card:EPIC_053_SRF/S1-04", "card:EPIC_053_SRF/S1-01", "governs") not in _reinforced_edge_set()

        with opener.open(
            f"http://127.0.0.1:{port}/api/doc?uid=EPIC_053_SRF/S1-04",
            timeout=5,
        ) as r_get:
            assert r_get.status == 200
            body_json = json.loads(r_get.read().decode("utf-8"))
            assert body_json["ok"] is True
        assert ("card:EPIC_053_SRF/S1-04", "card:EPIC_053_SRF/S1-01", "governs") in _reinforced_edge_set()
    finally:
        httpd.shutdown()
        httpd.server_close()

    # 5. `release_card(..., status="done")` confirms S1-05 -> S1-01 via verified_citation
    assert ("card:EPIC_053_SRF/S1-05", "card:EPIC_053_SRF/S1-01", "depends_on") not in _reinforced_edge_set()
    epic_mod.release_card(
        ep_obj,
        "S1-05",
        agent="owner",
        status="done",
        note="shipped",
        skip_skeptic=True,
    )
    assert ("card:EPIC_053_SRF/S1-05", "card:EPIC_053_SRF/S1-01", "depends_on") in _reinforced_edge_set()


def test_retroactive_privacy_flip_blocks_public_confirmation_leak(tmp_path: Path) -> None:
    """If a card is exposed while public and flipped to private before follow-up open,
    a public-context confirm MUST NOT write to edge_reinforcement_public."""
    repo = tmp_path / "retro_priv_repo"
    ep = _make_epic(repo, "specs/EPIC_054_RET")
    _make_card(ep, "S1-01", title="Public Root", body="retro_priv_probe root")
    _make_card(ep, "S1-02", title="Soon Private", body="was public", depends_on=["S1-01"])

    res = cns_recall.query_recall(repo, "retro_priv_probe", exclude_private=True, graph_weight=0.0, reinforce=True)
    assert res["meta"]["hebbian_neighbor_exposures_recorded"] == 1
    db_path = cns_recall.recall_index_path(repo)

    # Flip S1-02 to private on disk WITHOUT re-running build_or_refresh_recall_index (P1-2 regression!)
    _make_card(ep, "S1-02", title="Now Private", body="secret", visibility="private", depends_on=["S1-01"])

    # Public follow-up open must detect live on-disk privacy and NEVER write to edge_reinforcement_public
    conf_pub = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_054_RET",
        card_ids=["S1-02"],
        signal_kind="followup_open",
        exclude_private=True,
    )
    assert conf_pub["hebbian_edges_reinforced"] == 0
    assert conf_pub["confirmed_targets"] == []
    assert _count_table(db_path, "edge_reinforcement_public") == 0

    # Local private follow-up open routes strictly to edge_reinforcement_private
    conf_priv = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_054_RET",
        card_ids=["S1-02"],
        signal_kind="followup_open",
        exclude_private=False,
    )
    assert conf_priv["hebbian_edges_reinforced"] == 1
    assert _count_table(db_path, "edge_reinforcement_public") == 0
    assert _count_table(db_path, "edge_reinforcement_private") == 1


def test_seeded_chaos_hebbian_signal_invariants(tmp_path: Path) -> None:
    """Seeded 100-trial chaos fuzzer verifying zero PRIV-06 leakage and zero unconfirmed-neighbor reinforcement."""
    rng = random.Random(20261216)
    repo = tmp_path / "chaos_hebbian_repo"
    ep = _make_epic(repo, "specs/EPIC_055_CHAOS")
    _make_card(ep, "S1-01", title="Public Hub", body="chaos_hub_token alpha")
    _make_card(ep, "S1-02", title="Public Neighbor", body="chaos_leaf_pub", depends_on=["S1-01"])
    _make_card(ep, "S1-03", title="Private Neighbor", body="chaos_leaf_priv", visibility="private", depends_on=["S1-01"])
    cns_recall.build_or_refresh_recall_index(repo)
    db_path = cns_recall.recall_index_path(repo)

    # Confirm missing DB fail-safety on empty path
    empty_repo = tmp_path / "no_index_repo"
    empty_repo.mkdir()
    noop = cns_recall.confirm_hebbian_followup(empty_repo, epic_id="E", card_ids=["S1-01"])
    assert noop["hebbian_edges_reinforced"] == 0
    assert not cns_recall.recall_index_path(empty_repo).exists()

    base_t = time.time()
    for step in range(100):
        t_step = base_t + step * 30.0
        excl_priv = rng.choice([True, False])
        sig_kind = rng.choice(list(cns_recall.HEBBIAN_SIGNAL_KINDS))
        is_internal = rng.choice([True, False])
        in_win = rng.choice([True, False])
        touches_priv = rng.choice([True, False])

        # Pure gate invariants
        dec = cns_recall.evaluate_hebbian_signal_gate(sig_kind, is_internal, in_win, touches_priv, excl_priv)
        if touches_priv:
            assert dec != "reinforce_public"
        if sig_kind == "neighbor_exposure" or is_internal:
            assert dec not in ("reinforce_public", "reinforce_private")

        # Live DB randomized ops: query private, confirm public/private, verify private edge never in public table
        if step % 3 == 0:
            r = cns_recall.query_recall(
                repo,
                "chaos_hub_token",
                exclude_private=excl_priv,
                graph_weight=0.0,
                reinforce=not is_internal,
                refresh=False,
            )
            assert r["meta"]["hebbian_edges_reinforced"] == 0
        else:
            cns_recall.confirm_hebbian_followup(
                repo,
                epic_id="EPIC_055_CHAOS",
                card_ids=[rng.choice(["S1-02", "S1-03"])],
                signal_kind=rng.choice(["followup_open", "verified_citation"]),
                exclude_private=excl_priv,
                now_epoch=t_step + (1200.0 if not in_win else 5.0),
            )

    con = sqlite3.connect(str(db_path))
    pub_edges = con.execute("SELECT src_id, dst_id FROM edge_reinforcement_public").fetchall()
    pub_exps = con.execute("SELECT target_doc_id, src_id, dst_id FROM recall_recent_exposures_public").fetchall()
    con.close()
    assert all("S1-03" not in s and "S1-03" not in d for s, d in pub_edges)
    assert all("S1-03" not in t and "S1-03" not in s and "S1-03" not in d for t, s, d in pub_exps)


def test_p0_1_p1_3_private_card_and_private_epic_release_never_mutates_public_hebbian(
    tmp_path: Path,
) -> None:
    """P0-1 & P1-3 regression: releasing a private card (or a card in a private epic without card-level
    visibility: private) that cites a public card MUST NOT write edge_reinforcement_public or consume
    recall_recent_exposures_public."""
    repo = tmp_path / "p0_noninterference_repo"
    (repo / ".git").mkdir(parents=True, exist_ok=True)
    pub_ep = _make_epic(repo, "specs/EPIC_060_PUB")
    priv_ep = _make_epic(repo, "specs/EPIC_061_PRV", private=True)

    _make_card(pub_ep, "S1-01", title="Public Root", body="noninterf_pub_probe root")
    _make_card(pub_ep, "S1-02", title="Public Target", body="public neighbor", depends_on=["S1-01"])
    # Card in a private epic WITHOUT card-level visibility: private (tests P1-3 too) citing public S1-02
    _make_card(
        priv_ep,
        "S1-09",
        title="Private Epic Card",
        body="private work citing public card",
        status="in_progress",
        related=["EPIC_060_PUB/S1-02"],
    )

    pub_res = cns_recall.query_recall(repo, "noninterf_pub_probe", exclude_private=True, graph_weight=0.0, reinforce=True)
    assert pub_res["meta"]["hebbian_neighbor_exposures_recorded"] == 1
    db_path = cns_recall.recall_index_path(repo)
    assert _count_table(db_path, "recall_recent_exposures_public") == 1
    assert _count_table(db_path, "edge_reinforcement_public") == 0

    # Release private-epic card S1-09 as done -> MUST NOT touch public reinforcement or public exposure!
    epic_mod.release_card(
        epic_mod.Epic(priv_ep),
        "S1-09",
        agent="owner",
        status="done",
        note="private release",
        skip_skeptic=True,
    )
    assert _count_table(db_path, "edge_reinforcement_public") == 0
    assert _count_table(db_path, "recall_recent_exposures_public") == 1

    # Also test explicit caller_is_private=True on confirm_hebbian_followup directly
    res_priv_caller = cns_recall.confirm_hebbian_followup(
        repo,
        epic_id="EPIC_060_PUB",
        card_ids=["S1-02"],
        signal_kind="verified_citation",
        exclude_private=False,
        caller_is_private=True,
    )
    assert res_priv_caller["hebbian_edges_reinforced"] == 0
    assert _count_table(db_path, "edge_reinforcement_public") == 0
    assert _count_table(db_path, "recall_recent_exposures_public") == 1


def test_p1_1_mcp_readonly_profile_clamps_exclude_private_on_card_read(tmp_path: Path) -> None:
    """P1-1 regression: readonly MCP profile passing exclude_private=False on a public card MUST NOT
    consume recall_recent_exposures_private or write to edge_reinforcement_private."""
    repo = tmp_path / "p1_mcp_clamp_repo"
    (repo / ".git").mkdir(parents=True, exist_ok=True)
    ep = _make_epic(repo, "specs/EPIC_062_MCP")
    _make_card(ep, "S1-01", title="Private Seed", body="mcp_clamp_secret_tok", visibility="private")
    _make_card(ep, "S1-02", title="Public Neighbor", body="public target", depends_on=["S1-01"])

    priv_q = cns_recall.query_recall(repo, "mcp_clamp_secret_tok", exclude_private=False, graph_weight=0.0, reinforce=True)
    assert priv_q["meta"]["hebbian_neighbor_exposures_recorded"] == 1
    db_path = cns_recall.recall_index_path(repo)
    assert _count_table(db_path, "recall_recent_exposures_private") == 1

    # Readonly profile attempts to pass exclude_private=False while reading public S1-02
    ro_srv = cns_mcp.EosMcpServer(repo_root=repo, profile="readonly")
    out = cns_mcp._tool_card_read(
        ro_srv,
        {"epic": "EPIC_062_MCP", "card_id": "S1-02", "exclude_private": False},
    )
    assert out["card_id"] == "S1-02"
    assert _count_table(db_path, "edge_reinforcement_private") == 0
    assert _count_table(db_path, "recall_recent_exposures_private") == 1


def test_p2_1_readonly_db_intake_draft_decision_doc_and_multirepo_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """P2-1 coverage: 0o444 read-only confirm_hebbian_followup, cns_intake.draft_intake_reply(reinforce=False),
    GET /api/doc decision confirmation, and ?repo= multi-repo isolation."""
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    (repo_a / ".git").mkdir(parents=True, exist_ok=True)
    (repo_b / ".git").mkdir(parents=True, exist_ok=True)

    ep_a = _make_epic(repo_a, "specs/EPIC_063_RQA")
    _write_file(
        ep_a / "_cns" / "DECISIONS.md",
        "# Decisions\n\n## D-20261216-01 — Hebbian Decision\n- **status:** adopted\n"
        "- **date:** 2026-12-16\n- **decision:** decision_target_text\n",
    )
    _make_card(
        ep_a,
        "S1-01",
        title="Anchor Dec",
        body="dec_doc_probe_tok anchor",
        decisions=["D-20261216-01"],
    )

    ep_b = _make_epic(repo_b, "specs/EPIC_064_RQB")
    _make_card(ep_b, "S1-01", title="Repo B Root", body="repob_probe_tok root")
    _make_card(ep_b, "S1-02", title="Repo B Leaf", body="repob target", depends_on=["S1-01"])

    # Recall in both repos
    res_a = cns_recall.query_recall(repo_a, "dec_doc_probe_tok", graph_weight=0.0, reinforce=True)
    assert res_a["meta"]["hebbian_neighbor_exposures_recorded"] >= 1
    res_b = cns_recall.query_recall(repo_b, "repob_probe_tok", graph_weight=0.0, reinforce=True)
    assert res_b["meta"]["hebbian_neighbor_exposures_recorded"] == 1

    db_a = cns_recall.recall_index_path(repo_a)
    db_b = cns_recall.recall_index_path(repo_b)

    # 1. Read-only 0o444 SQLite DB fails safe with 0 writes and confirmed_targets == []
    db_a.chmod(0o444)
    try:
        ro_conf = cns_recall.confirm_hebbian_followup(
            repo_a,
            epic_id="EPIC_063_RQA",
            decision_ids=["D-20261216-01"],
            signal_kind="followup_open",
            exclude_private=True,
        )
        assert ro_conf["hebbian_edges_reinforced"] == 0
        assert ro_conf["confirmed_targets"] == []
    finally:
        db_a.chmod(0o600)

    # 2. Multi-repo Dashboard GET /api/doc confirms decision in repo_a and ?repo=repo_b card in repo_b ONLY
    httpd = cns_site.create_live_server(
        repo_a,
        port=0,
        writable=False,
        exclude_private=True,
        repos=[repo_a, repo_b],
    )
    port = httpd.server_port
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        # Open decision in repo_a via /api/doc
        with opener.open(
            f"http://127.0.0.1:{port}/api/doc?uid=EPIC_063_RQA/D-20261216-01",
            timeout=5,
        ) as r_dec:
            assert r_dec.status == 200
        assert _count_table(db_a, "edge_reinforcement_public") >= 1
        assert _count_table(db_b, "edge_reinforcement_public") == 0

        # Open card in repo_b via ?repo=repo_b
        with opener.open(
            f"http://127.0.0.1:{port}/api/doc?repo=repo_b&uid=EPIC_064_RQB/S1-02",
            timeout=5,
        ) as r_b:
            assert r_b.status == 200
        assert _count_table(db_b, "edge_reinforcement_public") == 1
    finally:
        httpd.shutdown()
        httpd.server_close()

    # 3. Verify cns_intake.draft_intake_reply passes reinforce=False to query_recall
    captured_kwargs: list[dict[str, object]] = []
    orig_qr = cns_recall.query_recall

    def _spy_query_recall(*a: object, **kw: object) -> dict[str, object]:
        captured_kwargs.append(dict(kw))
        return orig_qr(*a, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(cns_recall, "query_recall", _spy_query_recall)
    monkeypatch.setattr(
        cns_intake,
        "resolve_ship_notify_targets",
        lambda *_a, **_kw: {
            "targets": [
                {
                    "channel": "github_issue",
                    "visibility": "public",
                    "target_ref": "https://github.com/swarmcns/swarmcns/issues/1",
                    "subject": "Anchor Dec",
                }
            ],
            "inb_card_id": "INB-001",
        },
    )
    cns_intake.draft_intake_reply(repo_a, "S1-01", summary="dec_doc_probe_tok fixed", use_recall=True)
    assert captured_kwargs and captured_kwargs[-1].get("reinforce") is False
