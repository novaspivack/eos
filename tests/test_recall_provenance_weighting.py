"""Tests for SwarmCNS v2.4.0 provenance tiers, multipliers, and schema v4 migration (S1-07)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import yaml

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_recall  # noqa: E402
import epic as epic_mod  # noqa: E402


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


def _make_epic(repo: Path, rel_epic: str = "specs/EPIC_001_PRV") -> Path:
    ep_dir = repo / rel_epic
    (ep_dir / "_cns" / "work").mkdir(parents=True, exist_ok=True)
    _write_file(
        ep_dir / "_cns" / "EPIC.md",
        f"---\nid: {ep_dir.name}\ntitle: Provenance Recall Epic\nstatus: active\n---\n\n# {ep_dir.name}\n",
    )
    return ep_dir


def _make_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str,
    body: str,
    status: str = "todo",
    author: str | None = None,
    created_by: str = "worker-a",
    review_status: str | None = None,
    reviewed_by: str | None = None,
    reviewed_at: str | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    updated: str = "2026-12-16",
    extra_meta: dict[str, object] | None = None,
) -> Path:
    meta: dict[str, object] = {
        "id": card_id,
        "title": title,
        "stage": "S1",
        "status": status,
        "created_by": created_by,
        "depends_on": [],
        "updated": updated,
    }
    if author is not None:
        meta["author"] = author
    if review_status is not None:
        meta["review_status"] = review_status
    if reviewed_by is not None:
        meta["reviewed_by"] = reviewed_by
    if reviewed_at is not None:
        meta["reviewed_at"] = reviewed_at
    if evidence is not None:
        meta["evidence"] = evidence
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes
    if extra_meta:
        meta.update(extra_meta)
    fm = yaml.safe_dump(meta, sort_keys=False)
    return _write_file(
        ep_dir / "_cns" / "work" / f"{card_id}.md",
        f"---\n{fm}---\n\n# {card_id} — {title}\n\n## Scope\n\n{body}\n",
    )


def _write_receipt(
    repo: Path,
    ep_dir: Path,
    *,
    card_id: str,
    epic_id: str,
    content: str = "PASS 10 passed\n",
    status: str = "PASS",
    exit_code: int = 0,
) -> tuple[str, str]:
    rel_receipt = f"evidence/verify-{card_id}.log"
    rec_path = _write_file(ep_dir / rel_receipt, content)
    rec_sha = f"sha256:{hashlib.sha256(rec_path.read_bytes()).hexdigest()}"
    mirror_path = repo / ".cns-local" / "verify_receipts.jsonl"
    mirror_path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "receipt_schema": "v2",
        "receipt_sha256": rec_sha,
        "card_id": card_id,
        "epic": epic_id,
        "card_uid": f"{epic_id}/{card_id}",
        "status": status,
        "exit_code": exit_code,
        "receipt_path": f"specs/{epic_id}/{rel_receipt}",
    }
    with mirror_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    return rel_receipt, rec_sha


def test_provenance_tiers_weighting_and_prose_spoof_rejection(tmp_path: Path) -> None:
    repo = tmp_path / "prov_weight_repo"
    ep = _make_epic(repo)
    shared_body = "canary_provenance_weighting identical architectural token"

    # 1. verified_by_receipt + reviewed (1.30x)
    r_rel_1, r_sha_1 = _write_receipt(repo, ep, card_id="S1-01", epic_id="EPIC_001_PRV")
    _make_card(
        ep,
        "S1-01",
        title="Verified and reviewed",
        body=shared_body,
        status="done",
        author="alice",
        review_status="reviewed",
        reviewed_by="verifier-neon",
        reviewed_at="2026-12-16T10:00:00Z",
        evidence=[r_rel_1],
        evidence_hashes={r_rel_1: r_sha_1},
    )

    # 2. verified_by_receipt without review_status=reviewed (1.25x)
    r_rel_2, r_sha_2 = _write_receipt(repo, ep, card_id="S1-02", epic_id="EPIC_001_PRV")
    _make_card(
        ep,
        "S1-02",
        title="Verified unreviewed",
        body=shared_body,
        status="in_progress",
        author="bob",
        review_status="unreviewed",
        evidence=[r_rel_2],
        evidence_hashes={r_rel_2: r_sha_2},
    )

    # 3. human_reviewed without receipt (1.15x)
    _make_card(
        ep,
        "S1-03",
        title="Human reviewed",
        body=shared_body,
        status="done",
        author="carol",
        review_status="reviewed",
        reviewed_by="verifier-neon",
        reviewed_at="2026-12-16T10:00:00Z",
    )

    # 4. Spoofed self-claimed prose (claims verified_by_receipt in frontmatter/body/evidence, no real mirror match -> 1.0x unverified_claim)
    _make_card(
        ep,
        "S1-04",
        title="Spoofed verified_by_receipt",
        body=shared_body + " verified_by_receipt",
        status="todo",
        author="eve",
        evidence=["verified_by_receipt"],
        evidence_hashes={"evidence/fake.log": "sha256:" + ("a" * 64)},
        extra_meta={"provenance_tier": "verified_by_receipt"},
    )

    # 5. draft_note (0.75x)
    _make_card(
        ep,
        "S1-05",
        title="Draft note",
        body=shared_body,
        status="todo",
        author="dave",
        review_status="draft",
    )

    # 6. Standing decision + negative memory (dropped)
    _write_file(
        ep / "_cns" / "DECISIONS.md",
        "# Decisions\n\n"
        "## D-20261216-01 — Standing Provenance Rule\n"
        "- **date/time (ET):** 2026-12-16 09:00\n"
        "- **by:** nova\n"
        "- **standing:** true\n"
        "- **decision:** canary_provenance_weighting decision body.\n",
    )
    _make_card(
        ep,
        "S1-06",
        title="Rejected negative memory",
        body=shared_body,
        status="dropped",
        author="mallory",
    )

    res = cns_recall.query_recall(repo, "canary_provenance_weighting", graph_weight=0.0, no_decay=True)
    by_id = {a["card_id"]: a for a in res["anchors"]}

    assert by_id["S1-01"]["provenance_tier"] == "verified_by_receipt"
    assert by_id["S1-01"]["provenance_tag"] == "verified_by_receipt"
    assert by_id["S1-01"]["provenance_multiplier"] == pytest.approx(1.30)
    assert by_id["S1-01"]["author"] == "alice"
    assert by_id["S1-01"]["has_receipt"] is True
    assert by_id["S1-01"]["receipt_sha_valid"] is True

    assert by_id["S1-02"]["provenance_tier"] == "verified_by_receipt"
    assert by_id["S1-02"]["provenance_multiplier"] == pytest.approx(1.25)
    assert by_id["S1-02"]["author"] == "bob"

    assert by_id["S1-03"]["provenance_tier"] == "human_reviewed"
    assert by_id["S1-03"]["provenance_multiplier"] == pytest.approx(1.15)

    assert by_id["S1-04"]["provenance_tier"] == "unverified_claim"
    assert by_id["S1-04"]["provenance_multiplier"] == pytest.approx(1.0)
    assert by_id["S1-04"]["receipt_sha_valid"] is False

    assert by_id["S1-05"]["provenance_tier"] == "draft_note"
    assert by_id["S1-05"]["provenance_multiplier"] == pytest.approx(0.75)

    # Decision & negative memory also surface author and provenance_tier
    assert by_id["D-20261216-01"]["author"] == "nova"
    assert by_id["D-20261216-01"]["provenance_tier"] == "unverified_claim"
    assert by_id["S1-06"]["author"] == "mallory"
    assert by_id["S1-06"]["provenance_tier"] == "unverified_claim"

    # Exact ordering of identical-body cards by provenance multiplier
    ordered_cards = [
        a["card_id"]
        for a in res["anchors"]
        if a["card_id"] in {"S1-01", "S1-02", "S1-03", "S1-04", "S1-05"}
    ]
    assert ordered_cards == ["S1-01", "S1-02", "S1-03", "S1-04", "S1-05"]

    # Fenced hits also surface provenance_tier/provenance_tag/author
    fenced_by_id = {f["card_id"]: f for f in res["fenced_hits"]}
    assert fenced_by_id["S1-01"]["provenance_tier"] == "verified_by_receipt"
    assert fenced_by_id["S1-01"]["author"] == "alice"

    # CLI recall text surfaces [VERIFIED]
    rendered = cns_recall.format_recall_text(res)
    assert "[VERIFIED]" in rendered

    # search_cards_index also weights verified_by_receipt above unverified/draft
    idx_res = cns_recall.search_cards_index(repo, query="canary_provenance_weighting")
    assert idx_res["matches"][0]["card_id"] in {"S1-01", "S1-02"}
    idx_by_id = {m["card_id"]: m for m in idx_res["matches"]}
    assert idx_by_id["S1-01"]["provenance_tier"] == "verified_by_receipt"
    assert idx_by_id["S1-01"]["author"] == "alice"
    assert idx_by_id["S1-04"]["provenance_tier"] == "unverified_claim"
    assert idx_by_id["S1-01"]["score"] > idx_by_id["S1-03"]["score"] > idx_by_id["S1-04"]["score"] > idx_by_id["S1-05"]["score"]


def test_tampered_receipt_on_disk_invalidates_verified_by_receipt(tmp_path: Path) -> None:
    repo = tmp_path / "tamper_repo"
    ep = _make_epic(repo)
    r_rel, r_sha = _write_receipt(repo, ep, card_id="S1-01", epic_id="EPIC_001_PRV", content="PASS\n")
    _make_card(
        ep,
        "S1-01",
        title="Receipt tampered after verify",
        body="tamper_probe_token",
        status="todo",
        review_status="unreviewed",
        evidence=[r_rel],
        evidence_hashes={r_rel: r_sha},
    )
    # Tamper with receipt file on disk
    (ep / r_rel).write_text("TAMPERED FAIL\n", encoding="utf-8")

    res = cns_recall.query_recall(repo, "tamper_probe_token")
    hit = res["anchors"][0]
    assert hit["receipt_sha_valid"] is False
    assert hit["provenance_tier"] == "unverified_claim"
    assert hit["provenance_multiplier"] == pytest.approx(1.0)


def test_schema_v4_columns_and_legacy_recall_migration(tmp_path: Path) -> None:
    assert cns_recall.CARD_INDEX_SCHEMA_VERSION == "4"
    repo = tmp_path / "migrate_v4_repo"
    ep = _make_epic(repo)
    _make_card(ep, "S1-01", title="Migration check", body="migration_v4_token", author="alice")

    cns_recall.build_or_refresh_recall_index(repo)
    cns_recall.search_cards_index(repo)
    db_path = cns_recall.recall_index_path(repo)

    con = sqlite3.connect(str(db_path))
    try:
        card_cols = {str(r[1]) for r in con.execute("PRAGMA table_info(card_index)").fetchall()}
        expected_cols = {
            "author",
            "updated_epoch",
            "provenance_tier",
            "has_receipt",
            "receipt_sha_valid",
            "claimed_by",
            "held",
            "awaiting",
            "owns_paths_json",
            "reads_paths_json",
            "depends_on_json",
            "fast_filed",
            "acceptance_present",
            "visibility",
        }
        assert expected_cols.issubset(card_cols)
        idx_names = {
            str(r[0])
            for r in con.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
        }
        assert "idx_card_index_updated" in idx_names

        # Simulate pre-v2.4.0 docs table missing provenance columns & marker
        con.executescript(
            """
            CREATE TABLE docs_v232 (
                doc_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                epic_id TEXT NOT NULL,
                card_id TEXT NOT NULL,
                status TEXT NOT NULL,
                visibility TEXT NOT NULL,
                is_private INTEGER NOT NULL,
                standing INTEGER NOT NULL,
                updated_epoch REAL NOT NULL,
                rel_path TEXT NOT NULL,
                mtime_ns INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                tokens_meta TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'unreviewed',
                reviewed_by TEXT NOT NULL DEFAULT '',
                reviewed_at TEXT NOT NULL DEFAULT ''
            );
            INSERT INTO docs_v232 SELECT
                doc_id, kind, epic_id, card_id, status, visibility,
                is_private, standing, updated_epoch, rel_path,
                mtime_ns, sha256, title, body, tokens_meta,
                review_status, reviewed_by, reviewed_at
            FROM docs;
            DROP TABLE docs;
            ALTER TABLE docs_v232 RENAME TO docs;
            DELETE FROM recall_meta WHERE key = 'provenance_tier_v';
            """
        )
        con.commit()
    finally:
        con.close()

    res = cns_recall.query_recall(repo, "migration_v4_token", refresh=False)
    assert len(res["anchors"]) == 1
    assert res["anchors"][0]["author"] == "alice"
    assert res["anchors"][0]["provenance_tier"] == "unverified_claim"

    con2 = sqlite3.connect(str(db_path))
    try:
        docs_cols = {str(r[1]) for r in con2.execute("PRAGMA table_info(docs)").fetchall()}
        assert {"author", "provenance_tier", "has_receipt", "receipt_sha_valid"}.issubset(docs_cols)
    finally:
        con2.close()
