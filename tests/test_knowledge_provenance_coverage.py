"""Tests for SwarmCNS v2.4.0 output provenance coverage (EPIC_042_SWX/S1-09)."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
import yaml

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import claim_store as cs  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import epic as epic_mod  # noqa: E402
import knowledge  # noqa: E402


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


def _make_epic(
    repo: Path,
    rel_epic: str = "specs/EPIC_001_COV",
    *,
    private: bool = False,
) -> Path:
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
    status: str = "done",
    stage: str = "S1",
    kind: str | None = None,
    severity: str | None = None,
    review_status: str | None = None,
    visibility: str | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    spec: list[str] | None = None,
    decisions: list[str] | None = None,
    derives_from: list[str] | None = None,
    supports: list[str] | None = None,
    owns_paths: list[str] | None = None,
    depends_on: list[str] | None = None,
    tags: list[str] | None = None,
    updated: str = "2026-12-16",
    extra_meta: dict[str, object] | None = None,
) -> Path:
    meta: dict[str, object] = {
        "id": card_id,
        "title": title,
        "stage": stage,
        "status": status,
        "depends_on": depends_on or [],
        "owns_paths": owns_paths or [],
        "tags": tags or [],
        "updated": updated,
    }
    if kind is not None:
        meta["kind"] = kind
    if severity is not None:
        meta["severity"] = severity
    if review_status is not None:
        meta["review_status"] = review_status
    if visibility is not None:
        meta["visibility"] = visibility
    if evidence is not None:
        meta["evidence"] = evidence
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes
    if spec is not None:
        meta["spec"] = spec
    if decisions is not None:
        meta["decisions"] = decisions
    if derives_from is not None:
        meta["derives_from"] = derives_from
    if supports is not None:
        meta["supports"] = supports
    if extra_meta:
        meta.update(extra_meta)
    fm = yaml.safe_dump(meta, sort_keys=False)
    return _write_file(
        ep_dir / "_cns" / "work" / f"{card_id}.md",
        f"---\n{fm}---\n\n# {card_id} — {title}\n\n## Scope\n\nBody.\n",
    )


def test_empty_repo_returns_100_percent_coverage(tmp_path: Path) -> None:
    repo = tmp_path / "empty_repo"
    repo.mkdir()
    rep = knowledge.compute_provenance_coverage(repo)
    assert rep["ok"] is True
    assert rep["outputs_total"] == 0
    assert rep["linked_count"] == 0
    assert rep["unlinked_total"] == 0
    assert rep["stale_links"] == 0
    assert rep["excluded_drafts"] == 0
    assert rep["coverage_pct"] == 100.0
    assert rep["unlinked_tail"] == []
    txt = knowledge.format_provenance_coverage_text(rep)
    assert "100.00%" in txt
    assert "All outputs have valid provenance links." in txt


def test_outputs_inclusion_exclusion_and_anchor_types(tmp_path: Path) -> None:
    repo = tmp_path / "cov_repo"
    ep = _make_epic(repo, "specs/EPIC_001_COV")

    _write_file(ep / "001_001_SPEC.md", "# Spec 001\n\nValid specification.\n")
    _write_file(repo / "src" / "module_a.py", "def f():\n    return 1\n")
    ev_art = _write_file(ep / "evidence" / "ok.txt", "verified output\n")
    ev_sha = f"sha256:{hashlib.sha256(ev_art.read_bytes()).hexdigest()}"

    stale_art = _write_file(ep / "evidence" / "drifted.txt", "original\n")
    stale_sha = f"sha256:{hashlib.sha256(stale_art.read_bytes()).hexdigest()}"
    stale_art.write_text("mutated after hash\n", encoding="utf-8")

    # Linked outputs (7 total)
    _make_card(ep, "S1-01", title="Done with evidence", status="done", evidence=["pytest -q passed"])
    _make_card(ep, "S1-02", title="Complete with valid hash", status="complete", evidence_hashes={"evidence/ok.txt": ev_sha})
    _make_card(ep, "S1-03", title="Shipped with resolving spec", status="shipped", spec=["001_001_SPEC.md"])
    _make_card(ep, "S1-04", title="Done with resolving decision", status="done", decisions=["D-20261216-01"])
    _make_card(ep, "S1-05", title="Done with derives_from", status="done", derives_from=["S1-01"])
    _make_card(ep, "S1-06", title="Claim card with owns_paths", status="todo", kind="claim", owns_paths=["src/module_a.py"])
    _make_card(ep, "WCH-01", title="Ledger card with supports", status="deferred", kind="ledger", supports=["S1-01"])

    # Unlinked / stale outputs (4 total: 1 done unlinked, 1 stale hash, 1 open claim unlinked, 1 unlinked decision)
    _make_card(ep, "S1-07", title="Done with no provenance", status="done")
    _make_card(ep, "S1-08", title="Done with drifted hash", status="done", evidence_hashes={"evidence/drifted.txt": stale_sha})
    _make_card(ep, "S1-09", title="Open claim unlinked", status="todo", kind="claim", spec=["MISSING_SPEC.md"])

    # Excluded items: 2 drafts, 1 dropped card, 1 open normal todo, 1 archived card
    _make_card(ep, "S1-10", title="Draft note", status="done", review_status="draft")
    _make_card(ep, "S1-11", title="Draft kind note", status="todo", kind="draft_note")
    _make_card(ep, "S1-12", title="Dropped card", status="dropped")
    _make_card(ep, "S1-13", title="Normal todo card", status="todo")
    _make_card(ep, "S1-14", title="Archived card", status="done", extra_meta={"archived": True})

    # Decisions: 1 linked standing, 1 unlinked active, 1 superseded (excluded)
    _write_file(
        ep / "_cns" / "DECISIONS.md",
        "# Decisions\n\n"
        "## D-20261216-01 — Linked Standing Decision\n"
        "- **date/time (ET):** 2026-12-16 09:00\n"
        "- **standing:** true\n"
        "- **source:** specs/EPIC_001_COV/001_001_SPEC.md\n"
        "- **decision:** Keep invariants strict.\n\n"
        "## D-20261216-02 — Unlinked Active Decision\n"
        "- **date/time (ET):** 2026-12-16 09:30\n"
        "- **decision:** Needs provenance anchor.\n\n"
        "## D-20261216-03 — Old Superseded Decision\n"
        "- **date/time (ET):** 2026-12-15 09:00\n"
        "- **status:** superseded\n"
        "- **decision:** Replaced.\n",
    )

    # knowledge.py claims.yaml: 1 CURRENT claim, 1 stale NEEDS_REVIEW claim, 1 empty-refs claim
    _write_file(ep / "report.md", "# Bound One\nstable\n\n# Bound Two\nchanged\n")
    ref_ok = {
        "path": "report.md",
        "heading": "Bound One",
        "sha256": cs.sha(b"# Bound One\nstable\n\n"),
    }
    ref_stale = {
        "path": "report.md",
        "heading": "Bound Two",
        "sha256": cs.sha(b"# Bound Two\noriginal_before_edit\n"),
    }
    reg = {
        "schema_version": 1,
        "updated": "2026-12-16",
        "claims": [
            {
                "id": "C-OK",
                "title": "Valid claim",
                "verdict": "established",
                "resolution": "answered",
                "summary": "s",
                "reuse": "r",
                "remaining": "none",
                "papers": [],
                "owners": ["S1-01"],
                "aliases": [],
                "depends_on": [],
                "refs": [ref_ok],
            },
            {
                "id": "C-STALE",
                "title": "Stale claim",
                "verdict": "conditional",
                "resolution": "partial",
                "summary": "s",
                "reuse": "r",
                "remaining": "open",
                "papers": [],
                "owners": ["S1-01"],
                "aliases": [],
                "depends_on": [],
                "refs": [ref_stale],
            },
            {
                "id": "C-EMPTY",
                "title": "Unbound claim",
                "verdict": "open",
                "resolution": "open",
                "summary": "s",
                "reuse": "r",
                "remaining": "open",
                "papers": [],
                "owners": ["S1-01"],
                "aliases": [],
                "depends_on": [],
                "refs": [],
            },
        ],
    }
    _write_file(ep / "_cns" / "audit" / "claims.yaml", yaml.safe_dump(reg, sort_keys=False))

    rep = knowledge.compute_provenance_coverage(repo)
    # Linked: 7 cards/ledgers + 1 decision + 1 claim = 9
    # Unlinked: 3 cards (S1-07, S1-08, S1-09) + 1 decision (D-20261216-02) + 2 claims (C-STALE, C-EMPTY) = 6
    assert rep["outputs_total"] == 15
    assert rep["linked_count"] == 9
    assert rep["unlinked_total"] == 6
    assert rep["stale_links"] == 2  # S1-08 + C-STALE
    assert rep["excluded_drafts"] == 2  # S1-10 + S1-11
    assert rep["coverage_pct"] == round(100.0 * 9 / 15, 2)

    tail_uids = [item["uid"] for item in rep["unlinked_tail"]]
    # Tier 0 (done/decision_unlinked): D-20261216-02 and S1-07
    # Tier 1 (stale_binding): S1-08 and C-STALE
    # Tier 2 (open_claim): S1-09 and C-EMPTY
    assert set(tail_uids[:2]) == {"EPIC_001_COV/D-20261216-02", "EPIC_001_COV/S1-07"}
    assert set(tail_uids[2:4]) == {"EPIC_001_COV/S1-08", "EPIC_001_COV/claim/C-STALE"}
    assert set(tail_uids[4:6]) == {"EPIC_001_COV/S1-09", "EPIC_001_COV/claim/C-EMPTY"}

    formatted = knowledge.format_provenance_coverage_text(rep)
    assert "60.00% (9/15 linked" in formatted
    assert "stale_links=2" in formatted
    assert "excluded_drafts=2" in formatted


def test_unlinked_tail_deterministic_ranking_and_limit(tmp_path: Path) -> None:
    repo = tmp_path / "rank_repo"
    ep = _make_epic(repo, "specs/EPIC_002_RNK")

    # Same tier (done/decision_unlinked), different severities & downstream impacts
    _make_card(ep, "S1-01", title="P2 done no impact", status="done", severity="P2", updated="2026-12-16T10:00:00Z")
    _make_card(ep, "S1-02", title="P2 done high impact", status="done", severity="P2", updated="2026-12-15T10:00:00Z")
    _make_card(ep, "S1-03", title="Downstream A", status="todo", depends_on=["S1-02"])
    _make_card(ep, "S1-04", title="Downstream B", status="todo", depends_on=["S1-03"])
    _make_card(ep, "S1-05", title="P0 done critical", status="done", severity="P0", updated="2026-12-10T10:00:00Z")
    _make_card(ep, "S1-06", title="Stale P0", status="done", severity="P0", tags=["SOURCE_MISSING"], updated="2026-12-16T12:00:00Z")
    _make_card(ep, "S1-07", title="Open claim P0", status="todo", kind="claim", severity="P0", updated="2026-12-16T12:00:00Z")

    rep = knowledge.compute_provenance_coverage(repo, limit=3)
    assert rep["unlinked_total"] == 5
    assert rep["truncated"] is True
    assert len(rep["unlinked_tail"]) == 3
    assert [x["uid"] for x in rep["unlinked_tail"]] == [
        "EPIC_002_RNK/S1-05",  # tier 0, P0
        "EPIC_002_RNK/S1-02",  # tier 0, P2, impact=2 > S1-01 impact=0
        "EPIC_002_RNK/S1-01",  # tier 0, P2, impact=0
    ]
    assert rep["unlinked_tail"][1]["downstream_impact_count"] == 2

    full_rep = knowledge.compute_provenance_coverage(repo, limit=10)
    assert [x["uid"] for x in full_rep["unlinked_tail"]][3:] == [
        "EPIC_002_RNK/S1-06",  # tier 1 (stale_binding)
        "EPIC_002_RNK/S1-07",  # tier 2 (open_claim)
    ]


def test_priv06_strips_private_epics_cards_and_targets_before_computation(tmp_path: Path) -> None:
    repo = tmp_path / "priv_repo"
    pub_ep = _make_epic(repo, "specs/EPIC_001_PUB", private=False)
    priv_ep = _make_epic(repo, "internal/private/EPIC_999_SECRET", private=True)
    _write_file(
        repo / "cns" / "cns_repo_config.yaml",
        "schema_version: 1\nrepo_id: priv-cov\nstreams:\n  - id: secret_stream\n    kind: epics\n    path: internal/private\n    private: true\n",
    )

    # Public card with no local evidence, referencing ONLY a private card -> must NOT resolve when exclude_private=True
    _make_card(pub_ep, "S1-01", title="Public linked card", status="done", evidence=["ok"])
    _make_card(pub_ep, "S1-02", title="Public card pointing to private", status="done", supports=["EPIC_999_SECRET/S1-01"])
    _make_card(pub_ep, "S1-03", title="Private tagged card in public epic", status="done", visibility="private")
    _make_card(pub_ep, "S1-04", title="Private draft in public epic", status="done", visibility="private", review_status="draft")

    # Private epic cards & downstream dependents of public cards
    _make_card(priv_ep, "S1-01", title="Secret unlinked output", status="done", severity="P0")
    _make_card(priv_ep, "S1-02", title="Secret dependent on S1-02 pub", status="todo", depends_on=["EPIC_001_PUB/S1-02"])

    pub_rep = knowledge.compute_provenance_coverage(repo, exclude_private=True)
    assert pub_rep["outputs_total"] == 2  # Only S1-01 and S1-02 in EPIC_001_PUB
    assert pub_rep["linked_count"] == 1
    assert pub_rep["unlinked_total"] == 1
    assert pub_rep["excluded_drafts"] == 0  # Private draft S1-04 stripped BEFORE counting!
    assert pub_rep["coverage_pct"] == 50.0
    assert pub_rep["unlinked_tail"][0]["uid"] == "EPIC_001_PUB/S1-02"
    # Private dependent S1-02 in EPIC_999_SECRET must NOT inflate public downstream_impact_count
    assert pub_rep["unlinked_tail"][0]["downstream_impact_count"] == 0
    serialized = str(pub_rep) + knowledge.format_provenance_coverage_text(pub_rep)
    assert "EPIC_999_SECRET" not in serialized
    assert "Secret unlinked output" not in serialized
    assert "S1-03" not in serialized
    assert "S1-04" not in serialized

    # Targeted epic_filter on private epic when exclude_private=True yields 0 outputs, zero leak
    priv_filtered = knowledge.compute_provenance_coverage(repo, epic_filter="EPIC_999_SECRET", exclude_private=True)
    assert priv_filtered["outputs_total"] == 0
    assert priv_filtered["coverage_pct"] == 100.0
    assert priv_filtered["unlinked_tail"] == []

    # Without exclude_private, private epic & cards are included
    all_rep = knowledge.compute_provenance_coverage(repo, exclude_private=False)
    assert all_rep["outputs_total"] == 4
    assert all_rep["excluded_drafts"] == 1
