"""Tests for explicit review_status lifecycle, recall provenance surfacing, and Lean gate parity (S48-02-01)."""

from __future__ import annotations

import ast
from datetime import datetime
import os
from pathlib import Path
import re
import sqlite3
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_config  # noqa: E402
import cns_recall  # noqa: E402
import cns_review  # noqa: E402
import epic as epic_mod  # noqa: E402


def _write_file(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _make_epic(repo: Path, rel: str = "specs/EPIC_001_REV") -> Path:
    ep_dir = repo / rel
    (ep_dir / "_cns" / "work").mkdir(parents=True, exist_ok=True)
    _write_file(
        ep_dir / "_cns" / "EPIC.md",
        "---\nid: EPIC_001_REV\ntitle: Review Provenance Test Epic\nstatus: active\n---\n\n# EPIC_001_REV\n",
    )
    return ep_dir


def _make_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str,
    body: str,
    status: str = "todo",
    created_by: str = "worker-a",
    review_status: str | None = None,
    reviewed_by: str | None = None,
    reviewed_at: str | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    depends_on: list[str] | None = None,
    supersedes: list[str] | None = None,
) -> Path:
    lines = [
        "---",
        f"id: {card_id}",
        f'title: "{title}"',
        "stage: S1",
        f"status: {status}",
        f"created_by: {created_by}",
        f"depends_on: {depends_on or []}",
    ]
    if review_status is not None:
        lines.append(f"review_status: {review_status}")
    if reviewed_by is not None:
        lines.append(f"reviewed_by: {reviewed_by}")
    if reviewed_at is not None:
        lines.append(f'reviewed_at: "{reviewed_at}"')
    if evidence is not None:
        lines.append(f"evidence: {evidence}")
    if evidence_hashes is not None:
        lines.append(f"evidence_hashes: {evidence_hashes}")
    if supersedes is not None:
        lines.append(f"supersedes: {supersedes}")
    lines.extend(
        [
            'created: "2026-12-15"',
            'updated: "2026-12-15"',
            "---",
            "",
            f"# {card_id} — {title}",
            "",
            "## Scope",
            "",
            body,
            "",
            "## History",
            "",
            "- 2026-12-15 10:00 ET — created.",
            "",
        ]
    )
    return _write_file(ep_dir / "_cns" / "work" / f"{card_id}.md", "\n".join(lines))


# ---------------------------------------------------------------------------
# 1. Normalization
# ---------------------------------------------------------------------------


def test_normalize_review_status_explicit_and_legacy() -> None:
    assert cns_review.REVIEW_STATUSES == ("draft", "reviewed", "unreviewed")

    assert cns_review.normalize_review_status({"review_status": "draft", "status": "done", "evidence": ["x"]}) == "draft"
    assert cns_review.normalize_review_status({"review_status": "REVIEWED", "status": "todo"}) == "reviewed"
    assert cns_review.normalize_review_status({"review_status": " unreviewed "}) == "unreviewed"
    # Unknown explicit value fails closed to unreviewed
    assert cns_review.normalize_review_status({"review_status": "verified_magic", "status": "done", "evidence": ["x"]}) == "unreviewed"

    # Legacy cards without review_status
    assert cns_review.normalize_review_status({"status": "done", "evidence": ["pytest ok"]}) == "reviewed"
    assert cns_review.normalize_review_status({"status": "done", "evidence_hashes": {"a.py": "abc"}}) == "reviewed"
    assert cns_review.normalize_review_status({"status": "done", "evidence": [], "evidence_hashes": {}}) == "unreviewed"
    assert cns_review.normalize_review_status({"status": "done"}) == "unreviewed"
    assert cns_review.normalize_review_status({"status": "todo", "evidence": ["x"]}) == "unreviewed"
    assert cns_review.normalize_review_status({}) == "unreviewed"
    assert cns_review.normalize_review_status(None) == "unreviewed"


# ---------------------------------------------------------------------------
# 2. Transition Gate & Post-Edit Drift Demotion
# ---------------------------------------------------------------------------


def test_evaluate_review_transition_guards_and_drift() -> None:
    # Empty reviewer denied
    res_empty = cns_review.evaluate_review_transition(
        current_status="draft",
        action="mark_reviewed",
        actor="   ",
        author="worker-a",
    )
    assert res_empty["allowed"] is False
    assert res_empty["reason"] == "empty_reviewer"
    assert res_empty["next_status"] == "draft"

    # Non-owner self-review denied (case-insensitive)
    res_self = cns_review.evaluate_review_transition(
        current_status="draft",
        action="mark_reviewed",
        actor="Worker-A",
        author="worker-a",
        actor_is_owner=False,
    )
    assert res_self["allowed"] is False
    assert res_self["reason"] == "self_review_denied"
    assert res_self["next_status"] == "draft"

    # Distinct reviewer accepted
    res_peer = cns_review.evaluate_review_transition(
        current_status="draft",
        action="mark_reviewed",
        actor="verifier-neon",
        author="worker-a",
        actor_is_owner=False,
    )
    assert res_peer["allowed"] is True
    assert res_peer["next_status"] == "reviewed"
    assert res_peer["reason"] == "reviewed_ok"

    # Owner override allowed even when actor == author
    res_owner = cns_review.evaluate_review_transition(
        current_status="unreviewed",
        action="mark_reviewed",
        actor="nova",
        author="nova",
        actor_is_owner=True,
    )
    assert res_owner["allowed"] is True
    assert res_owner["next_status"] == "reviewed"
    assert res_owner["reason"] == "reviewed_ok"

    # Substantive content edit on reviewed card demotes to draft
    res_drift = cns_review.evaluate_review_transition(
        current_status="reviewed",
        action="edit_content",
        has_content_edit=True,
    )
    assert res_drift["allowed"] is True
    assert res_drift["next_status"] == "draft"
    assert res_drift["drift_demoted"] is True
    assert res_drift["reason"] == "post_edit_drift_demoted"

    # Non-content edit on reviewed preserves reviewed
    res_noop = cns_review.evaluate_review_transition(
        current_status="reviewed",
        action="edit_content",
        has_content_edit=False,
    )
    assert res_noop["allowed"] is True
    assert res_noop["next_status"] == "reviewed"
    assert res_noop["drift_demoted"] is False

    # Mark draft
    res_draft = cns_review.evaluate_review_transition(
        current_status="reviewed",
        action="mark_draft",
    )
    assert res_draft["allowed"] is True
    assert res_draft["next_status"] == "draft"
    assert res_draft["reason"] == "marked_draft"

    # Unknown action & invalid status fail closed
    res_unknown = cns_review.evaluate_review_transition(
        current_status="draft",
        action="approve_yolo",
        actor="verifier",
    )
    assert res_unknown["allowed"] is False
    assert res_unknown["reason"] == "unknown_action"

    res_bad_cur = cns_review.evaluate_review_transition(
        current_status="mystery",
        action="mark_reviewed",
        actor="verifier",
    )
    assert res_bad_cur["allowed"] is False
    assert res_bad_cur["reason"] == "invalid_current_status"


def test_demote_reviewed_on_edit_pure_copy() -> None:
    original = {
        "id": "S1-01",
        "review_status": "reviewed",
        "reviewed_by": "verifier",
        "reviewed_at": "2026-12-15T12:00:00Z",
    }
    updated, demoted = cns_review.demote_reviewed_on_edit(original)
    assert demoted is True
    assert updated["review_status"] == "draft"
    assert "reviewed_by" not in updated
    assert "reviewed_at" not in updated
    assert updated["demoted_from_reviewed"] is True
    # Original must remain untouched
    assert original["review_status"] == "reviewed"
    assert original["reviewed_by"] == "verifier"

    draft_meta = {"id": "S1-02", "review_status": "draft"}
    updated2, demoted2 = cns_review.demote_reviewed_on_edit(draft_meta)
    assert demoted2 is False
    assert updated2 == draft_meta
    assert updated2 is not draft_meta


# ---------------------------------------------------------------------------
# 3. Atomic mark_card_review_status
# ---------------------------------------------------------------------------


def test_mark_card_review_status_lifecycle_and_atomic_write(tmp_path: Path) -> None:
    ep = _make_epic(tmp_path)
    card_path = _make_card(
        ep,
        "S1-01",
        title="Draft working note",
        body="Initial architecture hypothesis.",
        created_by="worker-a",
        review_status="draft",
    )
    before_text = card_path.read_text(encoding="utf-8")

    # Self-review fails closed without touching disk
    with pytest.raises(cns_review.ReviewTransitionError) as exc_info:
        cns_review.mark_card_review_status(
            card_path,
            review_status="reviewed",
            reviewer="worker-a",
            owner_override=False,
        )
    assert exc_info.value.reason == "self_review_denied"
    assert card_path.read_text(encoding="utf-8") == before_text

    # Empty reviewer fails closed
    with pytest.raises(cns_review.ReviewTransitionError) as exc_empty:
        cns_review.mark_card_review_status(
            card_path,
            review_status="reviewed",
            reviewer="",
        )
    assert exc_empty.value.reason == "empty_reviewer"

    # Distinct reviewer succeeds
    res = cns_review.mark_card_review_status(
        card_path,
        review_status="reviewed",
        reviewer="verifier-neon",
        note="Verified invariants and tests",
    )
    assert res["ok"] is True
    assert res["previous_status"] == "draft"
    assert res["review_status"] == "reviewed"
    assert res["reviewed_by"] == "verifier-neon"
    datetime.fromisoformat(str(res["reviewed_at"]).replace("Z", "+00:00"))

    fm_raw, body, _ = epic_mod.split_front_matter(card_path.read_text(encoding="utf-8"))
    parsed = cns_config.yaml_safe_load(fm_raw)
    assert parsed["review_status"] == "reviewed"
    assert parsed["reviewed_by"] == "verifier-neon"
    assert str(parsed["reviewed_at"]).endswith("Z")
    assert "Verified invariants and tests" in body
    assert "Initial architecture hypothesis." in body

    # Marking back to draft clears reviewed_by and reviewed_at
    res_draft = cns_review.mark_card_review_status(
        card_path,
        review_status="draft",
        reviewer="worker-a",
        note="Reopened for edits",
    )
    assert res_draft["review_status"] == "draft"
    assert res_draft["reviewed_by"] is None
    assert res_draft["reviewed_at"] is None
    fm_raw2, body2, _ = epic_mod.split_front_matter(card_path.read_text(encoding="utf-8"))
    parsed2 = cns_config.yaml_safe_load(fm_raw2)
    assert parsed2["review_status"] == "draft"
    assert "reviewed_by" not in parsed2
    assert "reviewed_at" not in parsed2
    assert "Reopened for edits" in body2

    # Owner override succeeds even when reviewer matches author
    res_owner = cns_review.mark_card_review_status(
        card_path,
        review_status="reviewed",
        reviewer="worker-a",
        owner_override=True,
        note="Owner sign-off",
    )
    assert res_owner["review_status"] == "reviewed"
    assert res_owner["owner_override"] is True

    # Symlink path is rejected fail-closed
    link_path = ep / "_cns" / "work" / "S1-99.md"
    os.symlink(card_path, link_path)
    with pytest.raises(cns_review.ReviewError):
        cns_review.mark_card_review_status(
            link_path,
            review_status="reviewed",
            reviewer="verifier-neon",
        )


def test_mark_card_review_status_plain_note_without_frontmatter(tmp_path: Path) -> None:
    note_path = _write_file(tmp_path / "notes" / "scratch.md", "# Scratch Note\n\nSome working findings.\n")
    res = cns_review.mark_card_review_status(
        note_path,
        review_status="reviewed",
        reviewer="verifier-neon",
        note="Promoted scratch note",
    )
    assert res["review_status"] == "reviewed"
    text = note_path.read_text(encoding="utf-8")
    fm_raw, body, _ = epic_mod.split_front_matter(text)
    assert fm_raw is not None
    parsed = cns_config.yaml_safe_load(fm_raw)
    assert parsed["review_status"] == "reviewed"
    assert parsed["reviewed_by"] == "verifier-neon"
    assert "## History" in body
    assert "Promoted scratch note" in body


# ---------------------------------------------------------------------------
# 4. Recall Indexing, Ranking, Surfacing, Migration & reviewed_only Filtering
# ---------------------------------------------------------------------------


def test_recall_surfacing_badges_deterministic_ranking_and_reviewed_only(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    ep = _make_epic(repo)

    # Identical content across draft, unreviewed, and reviewed cards
    shared_body = "quantum_provenance_token cache invalidation architecture protocol"
    _make_card(
        ep,
        "S1-01",
        title="Quantum provenance architecture",
        body=shared_body,
        status="todo",
        review_status="draft",
    )
    _make_card(
        ep,
        "S1-02",
        title="Quantum provenance architecture",
        body=shared_body,
        status="todo",
        review_status="unreviewed",
    )
    _make_card(
        ep,
        "S1-03",
        title="Quantum provenance architecture",
        body=shared_body,
        status="done",
        review_status="reviewed",
        reviewed_by="verifier-neon",
        reviewed_at="2026-12-15T12:00:00Z",
    )
    # Legacy done card with evidence also normalizes to reviewed
    _make_card(
        ep,
        "S1-04",
        title="Quantum provenance architecture",
        body=shared_body,
        status="done",
        evidence=["pytest -q passed"],
    )

    res_all = cns_recall.query_recall(repo, "quantum_provenance_token", graph_weight=0.0, no_decay=True)
    anchors = res_all["anchors"]
    assert [a["card_id"] for a in anchors] == ["S1-03", "S1-04", "S1-02", "S1-01"]

    by_id = {a["card_id"]: a for a in anchors}
    assert by_id["S1-03"]["review_status"] == "reviewed"
    assert by_id["S1-03"]["reviewed_by"] == "verifier-neon"
    assert by_id["S1-03"]["reviewed_at"] == "2026-12-15T12:00:00Z"
    assert by_id["S1-03"]["review_multiplier"] == pytest.approx(1.15)
    assert by_id["S1-04"]["review_status"] == "reviewed"
    assert by_id["S1-02"]["review_status"] == "unreviewed"
    assert by_id["S1-02"]["review_multiplier"] == pytest.approx(1.0)
    assert by_id["S1-01"]["review_status"] == "draft"
    assert by_id["S1-01"]["review_multiplier"] == pytest.approx(0.75)

    # Exact deterministic provenance ratio on identical lexical content
    assert by_id["S1-03"]["score"] > by_id["S1-02"]["score"] > by_id["S1-01"]["score"]
    assert by_id["S1-03"]["score"] / by_id["S1-02"]["score"] == pytest.approx(1.15, rel=1e-4)
    assert by_id["S1-01"]["score"] / by_id["S1-02"]["score"] == pytest.approx(0.75, rel=1e-4)

    # Fenced hits also carry review_status provenance
    fenced_by_id = {f["card_id"]: f for f in res_all["fenced_hits"]}
    assert fenced_by_id["S1-03"]["review_status"] == "reviewed"
    assert fenced_by_id["S1-03"]["reviewed_by"] == "verifier-neon"
    assert fenced_by_id["S1-01"]["review_status"] == "draft"

    # CLI text formatting includes [REVIEWED] and [DRAFT — unreviewed]
    rendered_all = cns_recall.format_recall_text(res_all)
    assert "S1-03 (done," in rendered_all and "[REVIEWED]" in rendered_all
    assert "S1-01 (todo," in rendered_all and "[DRAFT — unreviewed]" in rendered_all

    # reviewed_only=True strictly excludes draft and unreviewed entries
    res_rev = cns_recall.query_recall(
        repo,
        "quantum_provenance_token",
        reviewed_only=True,
        graph_weight=0.0,
        no_decay=True,
    )
    assert res_rev["meta"]["reviewed_only"] is True
    assert {a["card_id"] for a in res_rev["anchors"]} == {"S1-03", "S1-04"}
    for item in res_rev["anchors"]:
        assert item["review_status"] == "reviewed"
    for gitems in res_rev["groups"].values():
        for item in gitems:
            assert item["review_status"] == "reviewed"
    for fitem in res_rev["fenced_hits"]:
        assert fitem["review_status"] == "reviewed"
    rendered_rev = cns_recall.format_recall_text(res_rev)
    assert "[DRAFT" not in rendered_rev
    assert "S1-01" not in rendered_rev
    assert "S1-02" not in rendered_rev


def test_recall_reviewed_only_blocks_superseded_or_bridged_drafts(tmp_path: Path) -> None:
    repo = tmp_path / "bridge_repo"
    ep = _make_epic(repo)

    _make_card(
        ep,
        "S1-01",
        title="Verified baseline spec",
        body="bridge_provenance_canary baseline architecture",
        status="done",
        review_status="reviewed",
        reviewed_by="verifier-neon",
        reviewed_at="2026-12-15T12:00:00Z",
    )
    _make_card(
        ep,
        "S1-02",
        title="Unverified draft replacement",
        body="bridge_provenance_canary draft proposal",
        status="todo",
        review_status="draft",
        supersedes=["S1-01"],
        depends_on=["S1-01"],
    )

    # Under default mode, S1-02 supersedes S1-01
    res_all = cns_recall.query_recall(repo, "bridge_provenance_canary")
    assert any(a["card_id"] == "S1-02" for a in res_all["anchors"])

    # Under reviewed_only=True, S1-02 is stripped pre-redirection & pre-BFS so S1-01 stays live and S1-02 never leaks
    res_rev = cns_recall.query_recall(repo, "bridge_provenance_canary", reviewed_only=True)
    assert [a["card_id"] for a in res_rev["anchors"]] == ["S1-01"]
    assert res_rev["bridges"] == []
    assert res_rev["meta"]["superseded_redirects"] == []


def test_recall_legacy_sqlite_migration_adds_review_columns_seamlessly(tmp_path: Path) -> None:
    repo = tmp_path / "legacy_db_repo"
    ep = _make_epic(repo)
    _make_card(
        ep,
        "S1-01",
        title="Legacy card migrated",
        body="legacy_migration_probe token",
        status="todo",
        review_status="draft",
    )
    cns_recall.build_or_refresh_recall_index(repo)
    db_path = cns_recall.recall_index_path(repo)

    # Simulate pre-v2.3.2 SQLite DB missing review_status, reviewed_by, reviewed_at on docs & review_status_v in recall_meta
    con = sqlite3.connect(str(db_path))
    try:
        con.executescript(
            """
            CREATE TABLE docs_old (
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
                tokens_meta TEXT NOT NULL
            );
            INSERT INTO docs_old SELECT
                doc_id, kind, epic_id, card_id, status, visibility,
                is_private, standing, updated_epoch, rel_path,
                mtime_ns, sha256, title, body, tokens_meta
            FROM docs;
            DROP TABLE docs;
            ALTER TABLE docs_old RENAME TO docs;
            DELETE FROM recall_meta WHERE key = 'review_status_v';
            """
        )
        con.commit()
    finally:
        con.close()

    # Querying with refresh=False triggers _db_needs_migration -> seamless migration
    res = cns_recall.query_recall(repo, "legacy_migration_probe", refresh=False)
    assert res["meta"]["schema_version"] == 2
    assert [a["card_id"] for a in res["anchors"]] == ["S1-01"]
    assert res["anchors"][0]["review_status"] == "draft"

    con2 = sqlite3.connect(str(db_path))
    try:
        cols = {str(r[1]) for r in con2.execute("PRAGMA table_info(docs)").fetchall()}
        assert {"review_status", "reviewed_by", "reviewed_at"}.issubset(cols)
    finally:
        con2.close()


# ---------------------------------------------------------------------------
# 5. Lean 4 Matrix Parity & Static Module Security Hygiene
# ---------------------------------------------------------------------------


def test_lean_review_status_gate_matrix_structure_and_python_parity() -> None:
    lean_path = REPO_ROOT / "formal" / "lean" / "CnsFormal" / "ReviewStatusGateMatrix.lean"
    assert lean_path.is_file()
    txt = lean_path.read_text(encoding="utf-8")
    assert "namespace CnsFormal.ReviewStatusGateMatrix" in txt
    assert "end CnsFormal.ReviewStatusGateMatrix" in txt
    assert not re.search(r"\b(sorry|admit|axiom)\b", txt), "Forbidden unproved Lean token found"

    for thm in (
        "non_owner_self_review_always_denied",
        "empty_reviewer_always_denied",
        "owner_review_allowed_when_actor_nonempty",
        "distinct_reviewer_allowed_when_actor_nonempty",
        "substantive_edit_on_reviewed_always_demotes_to_draft",
        "unknown_action_always_fails_closed",
        "reviewed_only_never_returns_draft_or_unreviewed",
    ):
        assert f"theorem {thm}" in txt

    # Exhaustive finite parity check across all 192 combinations matching Lean model
    for cur in cns_review.REVIEW_STATUSES:
        for act in ("mark_reviewed", "edit_content", "mark_draft", "unknown_action"):
            for actor_nonempty in (False, True):
                for same_actor in (False, True):
                    for is_owner in (False, True):
                        for has_edit in (False, True):
                            actor = "alice" if actor_nonempty else ""
                            author = "alice" if same_actor else "bob"
                            res = cns_review.evaluate_review_transition(
                                current_status=cur,
                                action=act,
                                actor=actor,
                                author=author,
                                actor_is_owner=is_owner,
                                has_content_edit=has_edit,
                            )
                            if act == "mark_reviewed" and not actor_nonempty:
                                assert res["allowed"] is False and res["reason"] == "empty_reviewer"
                            elif act == "mark_reviewed" and (not is_owner and same_actor):
                                assert res["allowed"] is False and res["reason"] == "self_review_denied"
                            elif act == "mark_reviewed":
                                assert res["allowed"] is True and res["next_status"] == "reviewed"
                            elif act == "edit_content" and cur == "reviewed" and has_edit:
                                assert res["allowed"] is True and res["next_status"] == "draft" and res["drift_demoted"] is True
                            elif act == "edit_content":
                                assert res["allowed"] is True and res["next_status"] == cur and res["drift_demoted"] is False
                            elif act == "mark_draft":
                                assert res["allowed"] is True and res["next_status"] == "draft"
                            else:
                                assert res["allowed"] is False and res["reason"] == "unknown_action"


def test_cns_review_module_is_pure_stdlib_zero_network_zero_subprocess() -> None:
    src = (FRAMEWORK_DIR / "cns_review.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    forbidden = {"urllib", "http", "socket", "requests", "httpx", "aiohttp", "subprocess", "epic"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top not in forbidden, f"Forbidden import in cns_review.py: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top not in forbidden, f"Forbidden import in cns_review.py: {node.module}"


def test_mcp_card_status_self_review_denial_is_atomic_no_partial_mutation(tmp_path: Path) -> None:
    import cns_mcp
    import epic as epic_mod

    repo = tmp_path / "mcp_atomic_review"
    repo.mkdir()
    ep_dir = repo / "specs" / "EPIC_001_REV"
    epic_mod.init_epic(ep_dir, "EPIC_001_REV", "Review Atomic", scope="Atomic MCP review")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Draft note by alice",
        "S1",
        status="todo",
        created_by="alice",
        extra_meta={"review_status": "draft"},
    )
    srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="alice")
    resp = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "cns_card_status",
                "arguments": {
                    "epic": "EPIC_001_REV",
                    "card_id": "S1-01",
                    "status": "blocked",
                    "note": "Attempting self-review while changing status",
                    "review_status": "reviewed",
                    "reviewed_by": "alice",
                },
            },
        }
    )
    assert resp.get("error") is not None or resp.get("result", {}).get("isError") is True
    # Card status MUST remain untouched ("todo") on disk — zero partial mutation!
    reloaded = epic_mod.parse_card(ep.work / "S1-01.md")
    assert reloaded.status == "todo"
    assert reloaded.opt("review_status") == "draft"


def test_triage_card_substantive_edit_demotes_reviewed_to_draft(tmp_path: Path) -> None:
    import epic as epic_mod

    repo = tmp_path / "triage_drift_repo"
    repo.mkdir()
    ep_dir = repo / "specs" / "EPIC_001_DRF"
    epic_mod.init_epic(ep_dir, "EPIC_001_DRF", "Drift Demotion", scope="Post-edit drift test")
    ep = epic_mod.load_epic(ep_dir)
    c_path = epic_mod.new_card(
        ep,
        "S1-01",
        "Reviewed card",
        "S1",
        status="todo",
        created_by="alice",
        extra_meta={"review_status": "draft"},
    )
    cns_review.mark_card_review_status(c_path, review_status="reviewed", reviewer="bob")
    assert epic_mod.parse_card(c_path).opt("review_status") == "reviewed"

    epic_mod.triage_card(ep, "S1-01", acceptance="Updated acceptance criteria")
    after = epic_mod.parse_card(c_path)
    assert after.opt("review_status") == "draft"
    assert not after.opt("reviewed_by")
    assert "[REVIEW DRIFT DEMOTED]" in c_path.read_text(encoding="utf-8")
