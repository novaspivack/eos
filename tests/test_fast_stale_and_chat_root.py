"""Tests for fast scan_repo_stale_evidence(), unified worktree ChatArchive + .chat.lock, and cns_site S1-01/S2-01 routes."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import audit_state
import cns_board
import cns_chat_store
import cns_control
import cns_site
import epic
import streams


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


class _InMemorySocket:
    """In-process socket stand-in so BaseHTTPRequestHandler runs inside sandboxes without TCP connect."""

    def __init__(self, raw_request: bytes) -> None:
        self._rfile = io.BytesIO(raw_request)
        self._wfile = io.BytesIO()

    def makefile(self, mode: str, *_args, **_kwargs):
        return self._rfile if "r" in mode else self._wfile

    def sendall(self, data: bytes) -> None:
        self._wfile.write(data)

    def close(self) -> None:
        pass


def _dispatch_handler_json(
    server,
    method: str,
    path: str,
    *,
    body: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict]:
    hdrs = {"Host": "127.0.0.1:8765", **(headers or {})}
    raw_body = b""
    if body is not None:
        raw_body = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
        hdrs["Content-Length"] = str(len(raw_body))
    req_lines = [f"{method} {path} HTTP/1.1"]
    req_lines.extend(f"{k}: {v}" for k, v in hdrs.items())
    raw_req = ("\r\n".join(req_lines) + "\r\n\r\n").encode("utf-8") + raw_body

    sock = _InMemorySocket(raw_req)
    server.RequestHandlerClass(sock, ("127.0.0.1", 12345), server)
    raw_resp = sock._wfile.getvalue()
    head_bytes, _, body_bytes = raw_resp.partition(b"\r\n\r\n")
    status_line = head_bytes.decode("utf-8", errors="replace").splitlines()[0]
    status_code = int(status_line.split()[1])
    return status_code, json.loads(body_bytes.decode("utf-8"))


# ---------------------------------------------------------------------------
# 1. Fast scan_repo_stale_evidence() on 50-epic synthetic repo
# ---------------------------------------------------------------------------

def test_fast_scan_repo_stale_evidence_50_epics_no_snapshot(tmp_path, monkeypatch):
    repo = tmp_path / "perf_repo"
    repo.mkdir()
    _git(repo, "init")
    (repo / ".gitignore").write_text("ignored_dir/\n", encoding="utf-8")

    # Populate 50 epics with specs, decisions, inbox entries, and clean cards
    for idx in range(50):
        ep_id = f"EPIC_{idx + 1:03d}_TST"
        ep_dir = repo / "specs" / "IN-PROCESS" / ep_id
        epic.init_epic(ep_dir, ep_id, f"Synthetic Epic {idx + 1}", light=False, scope="Perf test epic.")
        (ep_dir / "specs").mkdir(exist_ok=True)
        (ep_dir / "specs" / f"{idx + 1:03d}_001_TST_SPEC.md").write_text(
            f"# Spec {idx + 1}\n\nDetailed design notes.\n", encoding="utf-8"
        )
        ep = epic.load_epic(ep_dir)
        (ep.eos / "DECISIONS.md").write_text(
            "# Decisions\n\n## D-20261201-01 — Baseline\n- **Date:** 2026-12-01\n- **Status:** active\n",
            encoding="utf-8",
        )
        ev_file = ep_dir / "evidence" / "proof.md"
        ev_file.parent.mkdir(parents=True, exist_ok=True)
        ev_file.write_text("# Proof\n\n## Result\n\nVerified.\n", encoding="utf-8")
        epic.new_card(
            ep,
            "S1-01",
            f"Clean card {idx + 1}",
            "S1",
            None,
            None,
            None,
            None,
            [],
            [],
            [],
            ["evidence/proof.md"],
            "Clean card.",
            status="done",
        )

    # Epic 10: intentional missing evidence path + gitignored path
    ep10 = epic.load_epic(repo / "specs" / "IN-PROCESS" / "EPIC_010_TST")
    epic.new_card(
        ep10,
        "S1-02",
        "Card with missing evidence",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        ["evidence/deleted_report.md"],
        "Should be flagged.",
        status="done",
    )
    epic.new_card(
        ep10,
        "S1-03",
        "Card with gitignored evidence",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        ["ignored_dir/local_only.md"],
        "Ignored in tracked_only mode.",
        status="done",
    )

    # Epic 25: clean audit claim + Epic 30: drifted audit claim
    for ep_num, mutate in ((25, False), (30, True)):
        ep_dir = repo / "specs" / "IN-PROCESS" / f"EPIC_{ep_num:03d}_TST"
        ev_file = ep_dir / "evidence" / "proof.md"
        sha = audit_state.section_hash(ep_dir, {"path": "evidence/proof.md", "heading": "Result"})
        audit_dir = ep_dir / "_eos" / "audit"
        audit_dir.mkdir(parents=True, exist_ok=True)
        (audit_dir / "claims.yaml").write_text(
            "schema_version: 1\n"
            "updated: '2026-12-05'\n"
            "claims:\n"
            f"- id: CLM-{ep_num:03d}\n"
            f"  title: Audit claim {ep_num}\n"
            "  aliases: [claim]\n"
            "  verdict: established\n"
            "  resolution: answered\n"
            "  summary: Bound claim.\n"
            "  reuse: Safe.\n"
            "  remaining: none\n"
            "  owners: [S1-01]\n"
            "  papers: []\n"
            "  depends_on: []\n"
            "  refs:\n"
            "  - path: evidence/proof.md\n"
            "    heading: Result\n"
            f"    sha256: {sha}\n",
            encoding="utf-8",
        )
        if mutate:
            ev_file.write_text("# Proof\n\n## Result\n\nDrifted content!\n", encoding="utf-8")

    # Baseline full snapshot result BEFORE blocking collect_repo_snapshot
    expected_full = streams.collect_repo_snapshot(repo, tracked_only=True, epic_mod=epic)["audit"]["stale_evidence"]

    # Prove scan_repo_stale_evidence never calls collect_repo_snapshot or _find_epic_specs
    def _forbid(*_args, **_kwargs):
        raise AssertionError("scan_repo_stale_evidence must NOT call collect_repo_snapshot or _find_epic_specs")

    monkeypatch.setattr(streams, "collect_repo_snapshot", _forbid)
    monkeypatch.setattr(streams, "_find_epic_specs", _forbid)

    t0 = time.perf_counter()
    fast_tracked = streams.scan_repo_stale_evidence(repo, tracked_only=True, epic_mod=epic)
    elapsed = time.perf_counter() - t0

    assert elapsed < 2.0, f"Fast stale scan took {elapsed:.3f}s on 50 epics (expected < 2.0s)"
    assert fast_tracked == expected_full

    uids = {item["uid"]: item for item in fast_tracked}
    assert "EPIC_010_TST/S1-02" in uids
    assert "EPIC_030_TST/claim/CLM-030" in uids
    assert "EPIC_030_TST/S1-01" in uids  # edited evidence file on done card is now caught via SHA-256 hash mismatch!
    assert any("hash mismatch" in r for r in uids["EPIC_030_TST/S1-01"]["reasons"])
    assert "EPIC_010_TST/S1-03" not in uids  # gitignored skipped in tracked_only mode
    assert "EPIC_025_TST/claim/CLM-025" not in uids  # clean claim not flagged
    # Clean epics produce zero false positives
    assert len(uids) == 3

    # Non-tracked mode DOES report the missing ignored_dir evidence AND edited done-card evidence
    fast_all = streams.scan_repo_stale_evidence(repo, tracked_only=False, epic_mod=epic)
    assert {item["uid"] for item in fast_all} == {
        "EPIC_010_TST/S1-02",
        "EPIC_010_TST/S1-03",
        "EPIC_030_TST/S1-01",
        "EPIC_030_TST/claim/CLM-030",
    }


def test_fast_scan_repo_stale_evidence_respects_exclude_private(tmp_path, monkeypatch):
    repo = tmp_path / "priv_repo"
    repo.mkdir()
    _git(repo, "init")
    (repo / ".gitignore").write_text("private/\ninternal/\n.eos-local/\n", encoding="utf-8")
    cns_dir = repo / "eos"
    cns_dir.mkdir()
    cfg_path = cns_dir / "cns_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: priv-demo\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Public Epics\n"
        "    kind: epics_dir\n"
        "    path: specs\n"
        "  - id: crm\n"
        "    title: Private CRM\n"
        "    kind: epic_stream\n"
        "    private: true\n"
        "    path: private/EPIC_001_CRM\n",
        encoding="utf-8",
    )

    pub_ep_dir = repo / "specs" / "EPIC_001_PUB"
    epic.init_epic(pub_ep_dir, "EPIC_001_PUB", "Public Epic", light=False)
    epic.new_card(
        epic.load_epic(pub_ep_dir),
        "S1-01",
        "Missing pub evidence",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        ["evidence/pub_missing.md"],
        "Scope.",
    )

    priv_ep_dir = repo / "private" / "EPIC_001_CRM"
    epic.init_epic(priv_ep_dir, "EPIC_001_CRM", "Private CRM", light=False)
    epic.new_card(
        epic.load_epic(priv_ep_dir),
        "CRM-01",
        "Missing priv evidence",
        "CRM",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        ["evidence/priv_missing.md"],
        "Scope.",
    )

    monkeypatch.setattr(
        streams,
        "collect_repo_snapshot",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("must not call collect_repo_snapshot")),
    )

    with_priv = streams.scan_repo_stale_evidence(repo, config_path=cfg_path, exclude_private=False, epic_mod=epic)
    without_priv = streams.scan_repo_stale_evidence(repo, config_path=cfg_path, exclude_private=True, epic_mod=epic)
    assert {i["uid"] for i in with_priv} == {"EPIC_001_PUB/S1-01", "EPIC_001_CRM/CRM-01"}
    assert {i["uid"] for i in without_priv} == {"EPIC_001_PUB/S1-01"}


# ---------------------------------------------------------------------------
# 2. cns_chat_store worktree unification & advisory .chat.lock concurrency
# ---------------------------------------------------------------------------

def test_chat_store_resolves_linked_worktree_to_primary_root_and_non_git_fallback(tmp_path):
    # Non-git directory falls back cleanly to resolved path
    plain_dir = tmp_path / "not_a_git_repo"
    plain_dir.mkdir()
    plain_archive = cns_chat_store.ChatArchive(plain_dir)
    assert plain_archive.root == plain_dir.resolve() / ".eos-chat"

    # Real git repo + linked worktree
    primary = tmp_path / "primary_repo"
    primary.mkdir()
    _git(primary, "init")
    _git(primary, "config", "user.email", "test@example.com")
    _git(primary, "config", "user.name", "Test User")
    (primary / "README.md").write_text("# Test\n", encoding="utf-8")
    _git(primary, "add", "README.md")
    _git(primary, "commit", "-m", "init")

    worktree = tmp_path / "linked_worktree"
    _git(primary, "worktree", "add", str(worktree), "-b", "wt-branch")
    cns_board.clear_caches()

    arch_primary = cns_chat_store.ChatArchive(primary)
    arch_wt = cns_chat_store.ChatArchive(worktree)
    assert arch_wt.root == arch_primary.root
    assert arch_wt.root == primary.resolve() / ".eos-chat"

    # Turn written from linked worktree is immediately visible from primary checkout
    arch_wt.append_turn(
        user_text="Hello from linked worktree",
        assistant_text="Stored in unified chat archive",
        provider="local",
    )
    state_primary = arch_primary.get_state()
    assert len(state_primary["messages"]) == 2
    assert state_primary["messages"][0]["text"] == "Hello from linked worktree"
    assert (primary / ".eos-chat" / ".chat.lock").is_file()
    assert not (worktree / ".eos-chat").exists()

    # Settings saved with scope="repo" from worktree land in primary .eos-chat/settings.json
    cns_chat_store.save_settings(worktree, {"provider": "local", "context_budget_tokens": 12000}, scope="repo")
    assert (primary / ".eos-chat" / "settings.json").is_file()
    assert cns_chat_store.load_settings(primary)["context_budget_tokens"] == 12000


def test_chat_archive_concurrent_writes_under_flock_do_not_corrupt(tmp_path):
    repo = tmp_path / "concurrent_chat_repo"
    repo.mkdir()
    archive = cns_chat_store.ChatArchive(repo)

    def _worker(idx: int) -> dict:
        return archive.append_turn(
            user_text=f"Concurrent prompt {idx} " + ("detail " * 12),
            assistant_text=f"Concurrent reply {idx}",
            provider="local",
            budget_tokens=4000,
            rollover_ratio=0.50,
        )

    total_turns = 16
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_worker, range(total_turns)))

    assert len(results) == total_turns
    assert (archive.root / ".chat.lock").is_file()

    # Verify index.json and all phase JSONL files are valid and every turn was persisted
    idx_data = archive._load_index()
    total_user_msgs = 0
    for phase in idx_data["phases"]:
        msgs = archive.read_phase_messages(phase["id"])
        total_user_msgs += sum(1 for m in msgs if m.get("role") == "user")
    assert total_user_msgs == total_turns


# ---------------------------------------------------------------------------
# 3. cns_site S1-01 & S2-01 HTTP route wiring
# ---------------------------------------------------------------------------

def test_cns_site_board_post_sender_type_reorder_quick_add_and_board_enrichment(tmp_path, monkeypatch):
    repo = tmp_path / "site_routes_repo"
    repo.mkdir()
    (repo / ".git").mkdir()

    ep_dir = repo / "specs" / "EPIC_001_RTE"
    epic.init_epic(ep_dir, "EPIC_001_RTE", "Route Wiring Epic", light=False)
    ep = epic.load_epic(ep_dir)
    epic.new_card(ep, "S1-01", "First card", "S1", None, None, None, None, [], [], [], [], "First.")
    epic.new_card(ep, "S1-02", "Second card", "S1", None, None, None, None, [], [], [], [], "Second.")

    # Seed control.json with checkins, plus a pending invite & pending moderation item
    bdir = cns_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)
    ctrl_path = bdir / "control.json"
    ctrl_path.write_text(
        json.dumps({
            "schema_version": 2,
            "paused": True,
            "pause_epoch": 3,
            "reason": "Hold for owner review",
            "checkins": {
                "alice:worker-1": {
                    "agent": "worker-1",
                    "pause_epoch": 3,
                    "state": "paused_waiting",
                    "summary": "Waiting at checkpoint",
                }
            },
        }),
        encoding="utf-8",
    )
    (bdir / "invites.json").write_text(
        json.dumps({"invites": [
            {"invite_id": "INV-1", "status": "pending", "expires_at": "2099-01-01T00:00:00Z"},
            {"invite_id": "INV-2", "status": "redeemed", "expires_at": "2099-01-01T00:00:00Z"},
        ]}),
        encoding="utf-8",
    )
    (bdir / "moderation.json").write_text(
        json.dumps({
            "schema_version": 1,
            "items": {
                "MSG-1": {"id": "MSG-1", "approval_state": "pending_moderation"},
                "MSG-2": {"id": "MSG-2", "approval_state": "approved"},
            },
        }),
        encoding="utf-8",
    )

    # Capture calls to post_message, reorder_cards, and quick_capture_card
    captured_post_calls: list[dict] = []
    orig_post = cns_board.post_message

    def _spy_post(root_arg, **kwargs):
        captured_post_calls.append(dict(kwargs))
        clean_kw = {k: v for k, v in kwargs.items() if k not in ("sender_type", "priority")}
        return orig_post(root_arg, **clean_kw)

    # Give _spy_post an explicit sender_type & priority parameter so inspect.signature sees them
    def _spy_post_sig(
        root_arg,
        *,
        from_agent: str,
        message: str,
        to: str = "@all",
        kind: str = "note",
        reply_to: str | None = None,
        thread_id: str | None = None,
        role: str | None = None,
        tool: str | None = None,
        epic: str | None = None,
        card: str | None = None,
        sender_type: str | None = None,
        priority: str | None = None,
    ):
        return _spy_post(
            root_arg,
            from_agent=from_agent,
            message=message,
            to=to,
            kind=kind,
            reply_to=reply_to,
            thread_id=thread_id,
            role=role,
            tool=tool,
            epic=epic,
            card=card,
            sender_type=sender_type,
            priority=priority,
        )

    monkeypatch.setattr(cns_board, "post_message", _spy_post_sig)

    captured_reorders: list[dict] = []

    def _fake_reorder(repo_root, epic_id, ordered_card_ids, *, dragged_card_id=None, expected_queue_rev=None, epic_mod=None):
        captured_reorders.append({
            "epic_id": epic_id,
            "ordered_card_ids": ordered_card_ids,
            "dragged_card_id": dragged_card_id,
            "expected_queue_rev": expected_queue_rev,
        })
        if expected_queue_rev == "stale-rev":
            raise cns_control.ControlError(
                "Queue order changed concurrently",
                status=409,
                code="queue_rev_conflict",
                extra={"current_queue_rev": "q2:deadbeef"},
            )
        return {"ok": True, "queue_rev": "q3:cafebabe", "updated_cards": [dragged_card_id or ordered_card_ids[0]]}

    captured_quick_adds: list[dict] = []

    def _fake_quick_capture(repo_root, epic_id, title, *, priority=None, insert_position="bottom", epic_mod=None, **extra):
        captured_quick_adds.append({
            "epic_id": epic_id,
            "title": title,
            "priority": priority,
            "insert_position": insert_position,
            **extra,
        })
        return {"ok": True, "epic_id": epic_id, "card_id": "S1-03", "priority": priority, "insert_position": insert_position}

    monkeypatch.setattr(cns_control, "reorder_cards", _fake_reorder, raising=False)
    monkeypatch.setattr(cns_control, "quick_capture_card", _fake_quick_capture, raising=False)

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    headers = {"X-SwarmCNS-CSRF": server.cns_csrf_token, "Origin": "http://127.0.0.1:8765"}

    try:
        # 1. GET /api/board includes checkins, invites_count, moderation_queue_count + preserves existing keys
        st, board_data = _dispatch_handler_json(server, "GET", "/api/board")
        assert st == 200
        assert "active_count" in board_data and "control" in board_data and "messages" in board_data
        assert "alice:worker-1" in board_data["checkins"]
        assert board_data["invites_count"] == 1
        assert board_data["moderation_queue_count"] == 1

        # 2. POST /api/board/post defaults sender_type="human_owner" (and allows explicit override)
        st, post_res = _dispatch_handler_json(
            server,
            "POST",
            "/api/board/post",
            body={"from_agent": "owner", "to": "@all", "message": "Status check during pause"},
            headers=headers,
        )
        assert st == 200 and post_res["ok"] is True
        assert captured_post_calls[-1]["sender_type"] == "human_owner"

        st, _post_override = _dispatch_handler_json(
            server,
            "POST",
            "/api/board/post",
            body={"from_agent": "alice", "sender_type": "human_collaborator", "message": "Collab note"},
            headers=headers,
        )
        assert st == 200 and captured_post_calls[-1]["sender_type"] == "human_collaborator"

        # 3. POST /api/card/reorder forwards dragged_card_id & expected_queue_rev, and maps 409 queue_rev_conflict
        st, ok_reorder = _dispatch_handler_json(
            server,
            "POST",
            "/api/card/reorder",
            body={
                "epic_id": "EPIC_001_RTE",
                "ordered_card_ids": ["S1-02", "S1-01"],
                "dragged_card_id": "S1-02",
                "expected_queue_rev": "q1:12345678",
            },
            headers=headers,
        )
        assert st == 200 and ok_reorder["ok"] is True
        assert ok_reorder["result"]["queue_rev"] == "q3:cafebabe"
        assert captured_reorders[-1] == {
            "epic_id": "EPIC_001_RTE",
            "ordered_card_ids": ["S1-02", "S1-01"],
            "dragged_card_id": "S1-02",
            "expected_queue_rev": "q1:12345678",
        }

        st, conflict = _dispatch_handler_json(
            server,
            "POST",
            "/api/card/reorder",
            body={
                "epic_id": "EPIC_001_RTE",
                "ordered_card_ids": ["S1-02", "S1-01"],
                "dragged_card_id": "S1-02",
                "expected_queue_rev": "stale-rev",
            },
            headers=headers,
        )
        assert st == 409
        assert conflict["error"] == "queue_rev_conflict"
        assert conflict["current_queue_rev"] == "q2:deadbeef"

        # 4. POST /api/card/quick-add forwards priority and insert_position
        st, qa_res = _dispatch_handler_json(
            server,
            "POST",
            "/api/card/quick-add",
            body={
                "epic_id": "EPIC_001_RTE",
                "title": "Urgent hotfix",
                "priority": 100,
                "insert_position": "top",
            },
            headers=headers,
        )
        assert st == 200 and qa_res["ok"] is True
        assert captured_quick_adds[-1]["priority"] == 100
        assert captured_quick_adds[-1]["insert_position"] == "top"
    finally:
        server.server_close()
