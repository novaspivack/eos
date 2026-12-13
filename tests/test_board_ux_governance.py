"""Tests for EPIC_004_UXG Wave 1/2 backend APIs, governance, chronology, and Perf-3 scaling."""

from __future__ import annotations

import concurrent.futures
import gzip
import io
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board
import cns_config
import cns_control
import cns_device
import cns_site
import epic
import streams


class _InMemorySocket:
    """Minimal socket adapter so BaseHTTPRequestHandler runs without TCP connect."""

    def __init__(self, raw_request: bytes) -> None:
        self._rfile = io.BytesIO(raw_request)
        self._wfile = io.BytesIO()

    def makefile(self, mode: str, *_args, **_kwargs):
        return self._rfile if "r" in mode else self._wfile

    def sendall(self, data: bytes) -> None:
        self._wfile.write(data)

    def close(self) -> None:
        pass


def _http_call(
    server,
    method: str,
    path: str,
    *,
    body: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    hdrs = {"Host": "127.0.0.1:8765", "Connection": "close"}
    if headers:
        hdrs.update(headers)
    raw_body = b""
    if body is not None:
        raw_body = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
        hdrs.setdefault("Content-Length", str(len(raw_body)))
    lines = [f"{method} {path} HTTP/1.1"]
    for k, v in hdrs.items():
        lines.append(f"{k}: {v}")
    raw_req = ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + raw_body
    sock = _InMemorySocket(raw_req)
    server.RequestHandlerClass(sock, ("127.0.0.1", 55555), server)
    raw_resp = sock._wfile.getvalue()
    head, _, resp_body = raw_resp.partition(b"\r\n\r\n")
    head_lines = head.decode("latin-1").split("\r\n")
    status = int(head_lines[0].split(" ", 2)[1])
    resp_hdrs: dict[str, str] = {}
    for line in head_lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            resp_hdrs[k.strip().lower()] = v.strip()
    return status, resp_hdrs, resp_body


def _http_json(
    server,
    method: str,
    path: str,
    *,
    body: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], dict]:
    st, hdrs, raw = _http_call(server, method, path, body=body, headers=headers)
    if hdrs.get("content-encoding") == "gzip":
        raw = gzip.decompress(raw)
    data = json.loads(raw.decode("utf-8")) if raw else {}
    return st, hdrs, data


def _make_uxg_repo(tmp_path: Path, *, multi_user: bool = False, messaging_policy: str = "all_authorized", require_signed: bool = False) -> Path:
    repo = tmp_path / "uxg_repo"
    repo.mkdir()
    (repo / ".git").mkdir()

    cns_dir = repo / "eos"
    cns_dir.mkdir()
    team_block = ""
    if multi_user:
        team_block = (
            "team:\n"
            "  mode: multi_user\n"
            "  leader: alice\n"
            f"  messaging_policy: {messaging_policy}\n"
            f"  require_signed_board: {'true' if require_signed else 'false'}\n"
            "  allowed_signers_file: eos/allowed_signers\n"
            "  members:\n"
            "    - uid: u-alice\n"
            "      handle: alice\n"
            "      aliases: [lead]\n"
            "      role: leader\n"
            "      display_name: Alice Leader\n"
            "    - uid: u-bob\n"
            "      handle: bob\n"
            "      role: member\n"
            "      display_name: Bob Builder\n"
        )
    (cns_dir / "cns_repo_config.yaml").write_text(
        "# Governance config comment preserved\n"
        "repo_id: uxg-test\n"
        "approval_authority: Alice Leader\n"
        "push_policy: no_push\n"
        "worktree:\n"
        "  enabled: false\n"
        "validate:\n"
        "  worktree_check: false\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs/IN-PROCESS\n"
        + team_block,
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_UXT"
    epic.init_epic(ep_dir, "EPIC_001_UXT", "UX Test Epic", light=False, scope="Test UX governance.")
    ep = epic.load_epic(ep_dir)
    (ep_dir / "001_000_UXT_MASTER_ORCHESTRATION.md").write_text(
        "# Master Spec\n\nArchitecture overview.\n",
        encoding="utf-8",
    )
    (ep_dir / "specs").mkdir(exist_ok=True)
    (ep_dir / "specs" / "001_001_UXT_SUB.md").write_text(
        "# Sub Spec\n\nDetailed sub-spec body.\n",
        encoding="utf-8",
    )
    (ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n"
        "## D-20260715-01 — Summer DST ruling\n"
        "- **Date/Time (ET):** 2026-07-15 12:00 ET\n"
        "- **By:** alice\n"
        "- **Status:** active\n"
        "- **Decision:** Use EDT UTC-4 offset in summer.\n"
        "- **Supersedes:** []\n\n"
        "## D-20261205-01 — Winter EST ruling\n"
        "- **Date/Time (ET):** 2026-12-05 12:00 ET\n"
        "- **By:** alice\n"
        "- **Status:** active\n"
        "- **Decision:** Use EST UTC-5 offset in winter.\n"
        "- **Supersedes:** []\n",
        encoding="utf-8",
    )
    (ep.eos / "STATE.md").write_text(
        "# State\n\nLast checkpoint: **2026-12-05 14:30 ET**\n",
        encoding="utf-8",
    )
    epic.new_card(
        ep,
        "S1-01",
        "Initial unclaimed task",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Initial scope for S1-01.",
        status="todo",
        tags=["backend"],
        priority=1000,
    )
    epic.new_card(
        ep,
        "S1-02",
        "Claimed active task",
        "S1",
        None,
        None,
        None,
        "bob-worker",
        [],
        [],
        [],
        [],
        "Active scope for S1-02.",
        status="in_progress",
        tags=["api"],
        priority=2000,
    )

    if multi_user:
        local_dir = repo / ".cns-local"
        local_dir.mkdir(exist_ok=True)
        (local_dir / "identity.json").write_text(
            json.dumps({"uid": "u-alice", "handle": "alice", "display_name": "Alice Leader", "role": "leader"}),
            encoding="utf-8",
        )
    return repo


# ---------------------------------------------------------------------------
# 1. Human Attention Inbox + Cursors + Board Snapshot Enrichment + Caching
# ---------------------------------------------------------------------------


def test_human_attention_inbox_ack_and_snapshot_enrichment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cns_board.clear_caches()
    repo = _make_uxg_repo(tmp_path, multi_user=True)
    # Seed cached device profile so no subprocess runs, and spy on subprocess.run to forbid docker
    cns_device.save_device_profile(
        {"cpu_cores": 8, "ram_gb": 16.0, "disk_free_gb": 100.0, "max_tier": "unrestricted", "docker_available": None},
        cns_device.local_profile_path(repo),
    )
    orig_run = subprocess.run

    def _no_docker_run(cmd, *args, **kwargs):
        if cmd and cmd[0] == "docker":
            raise AssertionError("collect_board_snapshot must NEVER invoke docker!")
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", _no_docker_run)

    # Unrelated peer broadcast should NOT appear in human attention
    cns_board.post_message(repo, from_agent="worker-1", to="@worker-2", kind="note", message="Peer sync only")
    # Pre-pause checkin (backdated 30s) should NOT match pause_checkin rule (c)
    m_pre = cns_board.post_message(repo, from_agent="worker-1", to="@all", kind="checkin", message="Pre-pause heartbeat")
    mpath = cns_board.board_dir(repo) / "messages.jsonl"
    raw_lines = mpath.read_text(encoding="utf-8").splitlines()
    patched_lines = []
    for ln in raw_lines:
        obj = json.loads(ln)
        if obj.get("id") == m_pre["id"]:
            obj["ts"] = "2020-01-01T00:00:00Z"
        patched_lines.append(json.dumps(obj))
    mpath.write_text("\n".join(patched_lines) + "\n", encoding="utf-8")

    # (a) Direct to @owner, @leader, @humans, @<handle>, and alias @lead
    m_owner = cns_board.post_message(repo, from_agent="worker-1", to="@owner", kind="question", message="Need owner signoff")
    m_alias = cns_board.post_message(repo, from_agent="worker-2", to="@lead", kind="note", message="Direct to alias")

    # (b) Human-started thread + agent reply in thread
    m_human_root = cns_board.post_message(
        repo, from_agent="alice", user="alice", uid="u-alice", to="@worker-1", kind="directive",
        message="Check migration order", sender_type="human_owner", tool="dashboard",
    )
    m_thread_reply = cns_board.post_message(
        repo, from_agent="worker-1", to="@all", kind="answer", reply_to=m_human_root["id"],
        message="Checked and fixed migration order",
    )

    # (c) Pause + post-pause checkin
    cns_board.pause_board(repo, message="Pause for review", by="alice")
    m_checkin = cns_board.post_message(repo, from_agent="worker-1", to="@all", kind="checkin", message="Paused cleanly")

    # (d) Escalation & needs_human=True (use kind="question" while paused, since agent "note" is blocked during pause)
    m_esc = cns_board.post_message(repo, from_agent="worker-1", to="@all", kind="escalation", message="Blocked on secret")
    m_needs = cns_board.post_message(repo, from_agent="worker-2", to="@all", kind="question", message="Need review", needs_human=True)

    att = cns_board.collect_human_attention(repo, "alice", uid="u-alice", aliases=["lead"])
    att_ids = {it["id"]: it for it in att["items"]}
    assert m_owner["id"] in att_ids and "direct" in att_ids[m_owner["id"]]["attention_reasons"]
    assert m_alias["id"] in att_ids and "direct" in att_ids[m_alias["id"]]["attention_reasons"]
    assert m_thread_reply["id"] in att_ids and "human_thread" in att_ids[m_thread_reply["id"]]["attention_reasons"]
    assert m_checkin["id"] in att_ids and "pause_checkin" in att_ids[m_checkin["id"]]["attention_reasons"]
    assert m_esc["id"] in att_ids and "escalation" in att_ids[m_esc["id"]]["attention_reasons"]
    assert m_needs["id"] in att_ids and "needs_human" in att_ids[m_needs["id"]]["attention_reasons"]
    # Own human message is never unread
    if m_human_root["id"] in att_ids:
        assert att_ids[m_human_root["id"]]["unread"] is False
    assert att["unread_count"] == 6

    # Partial ack up_to m_thread_reply leaves m_checkin, m_esc, m_needs unread
    ack_partial = cns_board.ack_human_attention(repo, "alice", uid="u-alice", up_to_id=m_thread_reply["id"])
    assert ack_partial["cursor_key"] == "human:u-alice"
    assert ack_partial["unread_human_count"] == 3
    cursors = json.loads((cns_board.board_dir(repo) / "cursors.json").read_text(encoding="utf-8"))
    assert "human:u-alice" in cursors

    # Full ack via HTTP /api/board/ack drops unread_human_count to 0
    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": server.cns_csrf_token}
        st, _, board_before = _http_json(server, "GET", "/api/board")
        assert st == 200
        assert board_before["unread_human_count"] == 3
        assert board_before["local_identity"]["handle"] == "alice"
        assert board_before["team_config"]["leader"] == "alice"
        assert "reclaim_config" in board_before
        assert board_before["device_profile"]["cpu_cores"] == 8
        assert isinstance(board_before["moderation_queue"], list)
        assert isinstance(board_before["users"], dict)
        assert isinstance(board_before["invites"], list)

        st_ack, _, ack_resp = _http_json(server, "POST", "/api/board/ack", body={}, headers=hdrs)
        assert st_ack == 200
        assert ack_resp["ack"]["unread_human_count"] == 0
        assert ack_resp["board"]["unread_human_count"] == 0
    finally:
        server.server_close()


def test_board_file_cache_skips_redundant_reads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cns_board.clear_caches()
    repo = _make_uxg_repo(tmp_path, multi_user=False)
    cns_board.post_message(repo, from_agent="worker-1", to="@owner", kind="note", message="Warm cache test")

    # Warm the cache once
    snap1 = cns_board.collect_board_snapshot(repo)
    assert snap1["total_messages"] == 1

    read_calls = 0
    orig_read_text = Path.read_text

    def _counting_read_text(self: Path, *args, **kwargs):
        nonlocal read_calls
        if ".eos-board" in self.parts:
            read_calls += 1
        return orig_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", _counting_read_text)
    snap2 = cns_board.collect_board_snapshot(repo)
    assert snap2["total_messages"] == 1
    assert read_calls == 0


# ---------------------------------------------------------------------------
# 2. Moderation, Identity (409 + signed rename guard), Governance, Invite, Kick
# ---------------------------------------------------------------------------


def test_moderation_identity_governance_invite_and_kick_routes(tmp_path: Path) -> None:
    cns_board.clear_caches()
    repo = _make_uxg_repo(tmp_path, multi_user=True, messaging_policy="moderated", require_signed=True)
    signers = repo / "eos" / "allowed_signers"
    signers.write_text("alice ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAliceKey\n", encoding="utf-8")

    # Register alice & bob in users.json
    cns_board.register_user_handle(repo, "alice", uid="u-alice", role="leader")
    cns_board.register_user_handle(repo, "bob", uid="u-bob", role="member")

    # Bob posts under moderated policy -> lands in moderation_queue
    pending_item = cns_board.post_message(
        repo, from_agent="bob", user="bob", uid="u-bob", to="@all", kind="note", message="Bob proposal"
    )
    assert pending_item["approval_state"] == "pending_moderation"
    pending_item2 = cns_board.post_message(
        repo, from_agent="bob", user="bob", uid="u-bob", to="@all", kind="note", message="Bob bad note"
    )

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": server.cns_csrf_token}

        # Non-leader cannot moderate
        st_forb, _, err_forb = _http_json(
            server, "POST", "/api/board/moderate",
            body={"action": "approve", "item_id": pending_item["id"], "by": "bob"}, headers=hdrs,
        )
        assert st_forb == 403 and err_forb["error"] == "forbidden"

        # Leader edit_approve + reject
        st_app, _, res_app = _http_json(
            server, "POST", "/api/board/moderate",
            body={"action": "edit_approve", "item_id": pending_item["id"], "message": "Bob edited proposal"},
            headers=hdrs,
        )
        assert st_app == 200
        assert res_app["item"]["message"] == "Bob edited proposal"
        assert res_app["board"]["moderation_queue_count"] == 1

        st_rej, _, res_rej = _http_json(
            server, "POST", "/api/board/moderate",
            body={"action": "reject", "item_id": pending_item2["id"], "reason": "Off-topic"},
            headers=hdrs,
        )
        assert st_rej == 200
        assert res_rej["item"]["approval_state"] == "rejected"
        assert res_rej["board"]["moderation_queue_count"] == 0

        # Identity: collision returns 409 handle_conflict
        st_col, _, res_col = _http_json(
            server, "POST", "/api/board/identity",
            body={"uid": "u-alice", "handle": "bob"}, headers=hdrs,
        )
        # Signed board blocks unmapped handle first, so test mapped handle collision + signed block!
        assert st_col == 403 and res_col["error"] == "signed_board_rename_blocked"

        # Map alice-new and bob-alias in allowed_signers to test both 200 rename and 409 conflict
        signers.write_text(
            "alice ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAliceKey\n"
            "alice-new ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAliceKey\n"
            "bob ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBobKey\n",
            encoding="utf-8",
        )
        st_409, _, res_409 = _http_json(
            server, "POST", "/api/board/identity",
            body={"uid": "u-alice", "handle": "bob"}, headers=hdrs,
        )
        assert st_409 == 409 and res_409["error"] == "handle_conflict"

        st_ren, _, res_ren = _http_json(
            server, "POST", "/api/board/identity",
            body={"uid": "u-alice", "handle": "alice-new"}, headers=hdrs,
        )
        assert st_ren == 200
        assert res_ren["user"]["handle"] == "alice-new"
        assert "alice" in res_ren["user"]["previous_handles"]
        assert res_ren["local_identity"]["handle"] == "alice-new"
        assert stat.S_IMODE((repo / ".cns-local" / "identity.json").stat().st_mode) == 0o600

        # Restore alice handle for governance/invite tests (alice is in allowed_signers)
        st_back, _, _ = _http_json(
            server, "POST", "/api/board/identity",
            body={"uid": "u-alice", "handle": "alice"}, headers=hdrs,
        )
        assert st_back == 200

        # Governance: non-leader refused, leader succeeds & preserves YAML comments
        st_gforb, _, _ = _http_json(
            server, "POST", "/api/board/governance",
            body={"messaging_policy": "all_authorized", "by": "bob"}, headers=hdrs,
        )
        assert st_gforb == 403

        st_gov, _, res_gov = _http_json(
            server, "POST", "/api/board/governance",
            body={
                "messaging_policy": "all_authorized",
                "reclaim_policy": {"auto_reclaim_enabled": True, "idle_timeout_minutes": 45},
            },
            headers=hdrs,
        )
        assert st_gov == 200
        assert res_gov["team_config"]["messaging_policy"] == "all_authorized"
        assert res_gov["reclaim_config"]["auto_reclaim_enabled"] is True
        assert res_gov["reclaim_config"]["idle_timeout_minutes"] == 45
        cfg_text = (repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8")
        assert "# Governance config comment preserved" in cfg_text

        # Invite creation (Leader-only)
        st_inv_forb, _, _ = _http_json(
            server, "POST", "/api/board/invite",
            body={"github_username": "eve-dev", "role": "member", "by": "bob"}, headers=hdrs,
        )
        assert st_inv_forb == 403

        st_inv, _, res_inv = _http_json(
            server, "POST", "/api/board/invite",
            body={"github_username": "eve-dev", "role": "member", "handle": "eve"}, headers=hdrs,
        )
        assert st_inv == 200
        assert res_inv["invite"]["token"].startswith("eos-invite://v1/")
        assert any(i["handle"] == "eve" for i in res_inv["board"]["invites"])

        # Kick bob -> revokes bob AND auto-reclaims bob-worker's active card S1-02
        cns_board.record_presence(
            repo, agent="bob-worker", user="bob", epic="EPIC_001_UXT", card="S1-02"
        )
        st_kick, _, res_kick = _http_json(
            server, "POST", "/api/board/kick",
            body={"handle": "bob", "reason": "Rotated off project"}, headers=hdrs,
        )
        assert st_kick == 200
        assert res_kick["revoked"] is True
        assert any(rc["card_id"] == "S1-02" for rc in res_kick["reclaimed_cards"])
        ep = epic.load_epic(repo / "specs" / "IN-PROCESS" / "EPIC_001_UXT")
        cards_after, _ = epic.load_cards(ep)
        assert cards_after["S1-02"].status == "todo"
        assert not epic.is_card_claimed(cards_after["S1-02"])

        # Transfer leadership (note: test in a fresh config with bob still a member or alice->bob)
        st_xfer, _, res_xfer = _http_json(
            server, "POST", "/api/board/governance",
            body={"transfer_leader_to": "bob"}, headers=hdrs,
        )
        assert st_xfer == 200
        assert res_xfer["team_config"]["leader"] == "bob"
        bob_member = cns_config.find_team_member(res_xfer["team_config"], handle="bob")
        alice_member = cns_config.find_team_member(res_xfer["team_config"], handle="alice")
        assert bob_member is not None and bob_member["role"] == "leader"
        assert alice_member is not None and alice_member["role"] == "member"
    finally:
        server.server_close()


# ---------------------------------------------------------------------------
# 3. Card Reclaim, Card Edit (200 & 409), and Card Comments (claimed & unclaimed)
# ---------------------------------------------------------------------------


def test_card_reclaim_edit_and_comments_routes(tmp_path: Path) -> None:
    cns_board.clear_caches()
    repo = _make_uxg_repo(tmp_path, multi_user=True)
    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": server.cns_csrf_token}

        # 1. Edit unclaimed card S1-01 (and verify partial edit preserves priority!)
        st_edit, _, res_edit = _http_json(
            server, "POST", "/api/card/edit",
            body={
                "epic_id": "EPIC_001_UXT",
                "card_id": "S1-01",
                "title": "Updated S1-01 Title",
                "scope": "Refined scope body.",
                "tags": ["backend", "ux"],
                "owns_paths": ["framework/cns_board.py"],
                "hold": True,
                "hold_reason": "Wait for spec",
            },
            headers=hdrs,
        )
        assert st_edit == 200 and res_edit["ok"] is True
        ep = epic.load_epic(repo / "specs" / "IN-PROCESS" / "EPIC_001_UXT")
        cards, _ = epic.load_cards(ep)
        c1 = cards["S1-01"]
        assert c1.title == "Updated S1-01 Title"
        assert c1.meta["priority"] == 1000  # preserved because priority was omitted!
        assert c1.meta["hold"] is True
        assert c1.lst("tags") == ["backend", "ux"]
        assert c1.lst("owns_paths") == ["framework/cns_board.py"]
        raw_c1 = c1.path.read_text(encoding="utf-8")
        assert "Refined scope body." in raw_c1
        assert "[edited by alice]" in raw_c1

        # Board directive posted with kind="directive", sender_type="human_owner", priority="high"
        msgs = cns_board.read_messages(repo, limit=10)
        dir_msgs = [m for m in msgs if m.get("kind") == "directive" and m.get("card") == "S1-01"]
        assert dir_msgs
        assert dir_msgs[-1]["sender_type"] == "human_owner"
        assert dir_msgs[-1]["priority"] == "high"

        # 2. Edit claimed card S1-02 -> 409 card_claimed_by_agent
        st_claimed, _, res_claimed = _http_json(
            server, "POST", "/api/card/edit",
            body={"epic_id": "EPIC_001_UXT", "card_id": "S1-02", "title": "Should fail"},
            headers=hdrs,
        )
        assert st_claimed == 409 and res_claimed["error"] == "card_claimed_by_agent"

        # 3. Comment works on BOTH unclaimed S1-01 and claimed S1-02 without mutating claim state!
        for cid in ("S1-01", "S1-02"):
            st_c, _, res_c = _http_json(
                server, "POST", "/api/card/comment",
                body={"epic_id": "EPIC_001_UXT", "card_id": cid, "message": f"Handoff note on {cid}"},
                headers=hdrs,
            )
            assert st_c == 200 and res_c["ok"] is True

        cards_after_comment, _ = epic.load_cards(ep)
        assert cards_after_comment["S1-02"].status == "in_progress"
        assert epic.claimed_by(cards_after_comment["S1-02"]) == "bob-worker"
        assert cards_after_comment["S1-02"].meta["priority"] == 2000
        parsed_c2 = streams.parse_card_comments(cards_after_comment["S1-02"].body)
        assert len(parsed_c2) == 1
        assert parsed_c2[0]["author"] == "alice"
        assert parsed_c2[0]["text"] == "Handoff note on S1-02"

        # 4. Reclaim healthy S1-02: non-leader force -> 403, non-force healthy -> 409, leader force -> 200
        cns_board.record_presence(repo, agent="bob-worker", epic="EPIC_001_UXT", card="S1-02")
        st_rec_forb, _, _ = _http_json(
            server, "POST", "/api/card/reclaim",
            body={"epic_id": "EPIC_001_UXT", "card_id": "S1-02", "force": True, "by": "bob", "reason": "Try"},
            headers=hdrs,
        )
        assert st_rec_forb == 403

        st_rec_h, _, res_rec_h = _http_json(
            server, "POST", "/api/card/reclaim",
            body={"epic_id": "EPIC_001_UXT", "card_id": "S1-02", "force": False, "reason": "Try"},
            headers=hdrs,
        )
        assert st_rec_h == 409 and res_rec_h["error"] == "card_healthy"

        st_rec_ok, _, res_rec_ok = _http_json(
            server, "POST", "/api/card/reclaim",
            body={"epic_id": "EPIC_001_UXT", "card_id": "S1-02", "force": True, "to_status": "todo", "reason": "Reassign"},
            headers=hdrs,
        )
        assert st_rec_ok == 200 and res_rec_ok["result"]["new_status"] == "todo"
        assert res_rec_ok["result"]["claim_epoch"] >= 1
    finally:
        server.server_close()


def test_card_queue_sort_key_dict_bug_tag() -> None:
    bug_dict = {"id": "S1-09", "stage": "S1", "tags": ["bug", "P0"], "priority": 500}
    normal_dict = {"id": "S1-01", "stage": "S1", "tags": ["core"], "priority": 500}
    assert cns_control.card_queue_sort_key(bug_dict) < cns_control.card_queue_sort_key(normal_dict)


# ---------------------------------------------------------------------------
# 4. ET->UTC Chronology, Lite Snapshot, Per-File Cache, /api/doc, /api/chronology
# ---------------------------------------------------------------------------


def test_chronology_et_utc_lite_snapshot_doc_and_streams_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    streams.clear_caches()
    cns_board.clear_caches()
    repo = _make_uxg_repo(tmp_path, multi_user=False)

    # Full snapshot (lite=False) includes markdown and chronology_static
    full_snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=False)
    assert full_snap["meta"]["lite"] is False
    assert full_snap["chronology_count"] == len(full_snap["chronology_static"])
    assert full_snap["chronology_count"] >= 4
    decs = {d["id"]: d for d in full_snap["decisions"]}
    assert decs["D-20260715-01"]["by"] == "alice"
    # Summer EDT (UTC-4): 12:00 ET -> 16:00:00Z; Winter EST (UTC-5): 12:00 ET -> 17:00:00Z
    assert decs["D-20260715-01"]["ts_utc"] == "2026-07-15T16:00:00Z"
    assert decs["D-20261205-01"]["ts_utc"] == "2026-12-05T17:00:00Z"
    # Sorted newest-first
    ts_list = [e["ts_utc"] for e in full_snap["chronology_static"]]
    assert ts_list == sorted(ts_list, reverse=True)
    # Cards carry comments & comment_count + markdown in full mode
    c1 = next(it for it in full_snap["items"] if it["id"] == "S1-01")
    assert "markdown" in c1 and c1["comment_count"] == 0 and c1["comments"] == []

    # Lite snapshot omits markdown on items/specs and omits chronology_static
    lite_snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
    assert lite_snap["meta"]["lite"] is True
    assert "chronology_static" not in lite_snap
    assert lite_snap["chronology_count"] == full_snap["chronology_count"]
    c1_lite = next(it for it in lite_snap["items"] if it["id"] == "S1-01")
    assert "markdown" not in c1_lite
    assert "markdown" not in lite_snap["epics"][0]["master_doc"]
    assert "markdown" not in lite_snap["epics"][0]["specs"][0]

    # Warm streams cache skips re-reading/re-parsing unchanged card/spec/decision files
    yaml_calls_warm = 0
    orig_yaml_load = cns_config.yaml_safe_load

    def _spy_yaml_load(stream):
        nonlocal yaml_calls_warm
        yaml_calls_warm += 1
        return orig_yaml_load(stream)

    card_reads = 0
    orig_read_text = Path.read_text

    def _spy_read_text(self: Path, *args, **kwargs):
        nonlocal card_reads
        if "_eos" in self.parts and "work" in self.parts:
            card_reads += 1
        return orig_read_text(self, *args, **kwargs)

    monkeypatch.setattr(cns_config, "yaml_safe_load", _spy_yaml_load)
    monkeypatch.setattr(Path, "read_text", _spy_read_text)
    streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
    assert card_reads == 0

    streams.clear_caches()
    yaml_calls_cold = 0
    monkeypatch.setattr(cns_config, "yaml_safe_load", lambda s: (locals().__setitem__("_", None) or orig_yaml_load(s)))
    # Count cold YAML loads cleanly
    cold_counter = [0]

    def _spy_yaml_cold(stream):
        cold_counter[0] += 1
        return orig_yaml_load(stream)

    monkeypatch.setattr(cns_config, "yaml_safe_load", _spy_yaml_cold)
    streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
    assert cold_counter[0] >= yaml_calls_warm + 2

    # Decoupling: heartbeat & board message do NOT change snapshot_hash; heartbeat last_seen does NOT change board_hash
    hash_before = lite_snap["meta"]["snapshot_hash"]
    b_before = cns_board.collect_board_snapshot(repo)["board_hash"]
    cns_board.record_presence(repo, agent="worker-1", status="active", epic="EPIC_001_UXT", card="S1-02")
    b_hb1 = cns_board.collect_board_snapshot(repo)["board_hash"]
    time.sleep(0.02)
    cns_board.record_presence(repo, agent="worker-1", status="active", epic="EPIC_001_UXT", card="S1-02")
    b_hb2 = cns_board.collect_board_snapshot(repo)["board_hash"]
    assert b_hb1 == b_hb2  # volatile last_seen decoupled from board_hash
    cns_board.post_message(repo, from_agent="worker-1", to="@all", kind="note", message="Board event")
    snap_after_board = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
    assert snap_after_board["meta"]["snapshot_hash"] == hash_before
    assert snap_after_board["board"]["board_hash"] != b_before

    # HTTP /api/snapshot.json (lite vs ?full=1), /api/doc (valid + traversal rejection), /api/chronology
    outside = tmp_path / "secret_outside.md"
    outside.write_text("TOP SECRET", encoding="utf-8")
    symlink_doc = repo / "specs" / "escape_link.md"
    symlink_doc.symlink_to(outside)

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        st_l, _, d_lite = _http_json(server, "GET", "/api/snapshot.json")
        assert st_l == 200 and d_lite["meta"]["lite"] is True and "chronology_static" not in d_lite

        st_f, _, d_full = _http_json(server, "GET", "/api/snapshot.json?full=1")
        assert st_f == 200 and d_full["meta"]["lite"] is False and "chronology_static" in d_full

        st_doc, _, doc_ok = _http_json(server, "GET", "/api/doc?uid=EPIC_001_UXT/S1-01")
        assert st_doc == 200 and "Initial scope for S1-01." in doc_ok["markdown"]

        st_sp, _, sp_ok = _http_json(server, "GET", "/api/doc?uid=spec/EPIC_001_UXT/001_001_UXT_SUB")
        assert st_sp == 200 and "Detailed sub-spec body." in sp_ok["markdown"]

        for bad_q in ("?path=../secret_outside.md", f"?path={outside}", "?path=specs/escape_link.md"):
            st_bad, _, err_bad = _http_json(server, "GET", f"/api/doc{bad_q}")
            assert st_bad == 400 and err_bad["error"] == "path_escape"

        st_ch, _, chron_res = _http_json(server, "GET", "/api/chronology")
        assert st_ch == 200 and chron_res["ok"] is True
        assert chron_res["board_count"] >= 1 and chron_res["static_count"] >= 4
        assert any(e["kind"] == "board_note" for e in chron_res["events"])
    finally:
        server.server_close()


# ---------------------------------------------------------------------------
# 5. ETag/304, gzip > 64KB, server_boot_id, and single-flight build lock
# ---------------------------------------------------------------------------


def test_etag_304_gzip_boot_id_and_single_flight(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _make_uxg_repo(tmp_path, multi_user=False)
    # Create a large spec (> 70KB) so ?full=1 snapshot crosses 65536 bytes for gzip test
    big_spec = repo / "specs" / "IN-PROCESS" / "EPIC_001_UXT" / "specs" / "001_002_UXT_BIG.md"
    big_spec.write_text("# Big Spec\n\n" + ("Lorem ipsum dolor sit amet. " * 3000) + "\n", encoding="utf-8")

    build_count = 0
    orig_collect = streams.collect_repo_snapshot

    def _slow_collect(*args, **kwargs):
        nonlocal build_count
        build_count += 1
        time.sleep(0.08)
        return orig_collect(*args, **kwargs)

    monkeypatch.setattr(streams, "collect_repo_snapshot", _slow_collect)

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        # 1. Single-flight lock: 4 concurrent requests on cold cache execute collect_repo_snapshot ONCE
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(_http_json, server, "GET", "/api/snapshot.json") for _ in range(4)]
            results = [f.result() for f in futs]
        assert all(st == 200 for st, _, _ in results)
        assert build_count == 1

        # 2. server_boot_id in X-EOS-Boot-Id, HTML RUNTIME, and 403 invalid_csrf
        st_html, hdrs_html, raw_html = _http_call(server, "GET", "/")
        assert st_html == 200
        boot_id = hdrs_html.get("x-eos-boot-id")
        assert boot_id and boot_id == server.cns_boot_id
        assert f'"server_boot_id": "{boot_id}"' in raw_html.decode("utf-8")

        st_csrf, hdrs_csrf, data_csrf = _http_json(
            server, "POST", "/api/board/ack", body={}, headers={"X-SwarmCNS-CSRF": "wrong"}
        )
        assert st_csrf == 403
        assert data_csrf["error"] == "invalid_csrf"
        assert data_csrf["server_boot_id"] == boot_id
        assert hdrs_csrf.get("x-eos-boot-id") == boot_id

        # 3. ETag / If-None-Match -> 304 Not Modified on /api/snapshot.json and /api/board
        st_s1, hdrs_s1, _ = _http_json(server, "GET", "/api/snapshot.json")
        assert st_s1 == 200 and hdrs_s1.get("etag")
        st_s304, hdrs_s304, body_s304 = _http_call(
            server, "GET", "/api/snapshot.json", headers={"If-None-Match": hdrs_s1["etag"]}
        )
        assert st_s304 == 304 and body_s304 == b""
        assert hdrs_s304.get("etag") == hdrs_s1["etag"]

        st_b1, hdrs_b1, _ = _http_json(server, "GET", "/api/board")
        assert st_b1 == 200 and hdrs_b1.get("etag")
        st_b304, _, body_b304 = _http_call(
            server, "GET", "/api/board", headers={"If-None-Match": hdrs_b1["etag"]}
        )
        assert st_b304 == 304 and body_b304 == b""

        # 4. gzip compression (> 65536 bytes when Accept-Encoding: gzip, skipped for small payloads)
        st_sm, hdrs_sm, _ = _http_call(server, "GET", "/api/board", headers={"Accept-Encoding": "gzip"})
        assert st_sm == 200 and "content-encoding" not in hdrs_sm

        st_gz, hdrs_gz, raw_gz = _http_call(
            server, "GET", "/api/snapshot.json?full=1", headers={"Accept-Encoding": "gzip"}
        )
        assert st_gz == 200
        assert hdrs_gz.get("content-encoding") == "gzip"
        assert "accept-encoding" in (hdrs_gz.get("vary") or "").lower()
        decompressed = json.loads(gzip.decompress(raw_gz).decode("utf-8"))
        assert decompressed["meta"]["lite"] is False
    finally:
        server.server_close()


def test_local_device_capacity_override_and_reset_route(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cns_board.clear_caches()
    repo = _make_uxg_repo(tmp_path, multi_user=False)
    gpath = tmp_path / "global_device_profile.json"
    detected_hw = {
        "cpu_cores": 12,
        "ram_gb": 64.0,
        "disk_free_gb": 400.0,
        "gpu": {"available": True, "name": "Test GPU", "vram_gb": 24.0},
        "docker_available": True,
        "max_tier": "unrestricted",
        "hostname": "dev-workstation",
        "detected_epoch": time.time(),
    }
    gpath.write_text(json.dumps(detected_hw), encoding="utf-8")
    monkeypatch.setattr(cns_device, "global_profile_path", lambda: gpath)

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": server.cns_csrf_token}
        st0, _, board0 = _http_json(server, "GET", "/api/board")
        assert st0 == 200
        assert board0["device_profile"]["cpu_cores"] == 12
        assert board0["device_profile"]["max_tier"] == "unrestricted"
        assert board0["device_profile_overridden"] is False
        assert board0["device_profile_detected"]["cpu_cores"] == 12
        assert isinstance(board0.get("trust_summary"), dict)
        assert board0["trust_summary"]["ok"] is True
        assert board0["usage_24h"] == {
            "claims_24h": 0,
            "tokens_24h": 0,
            "cost_usd_24h": 0.0,
            "events_24h": 0,
            "has_cost_telemetry_24h": False,
            "unpriced_events_24h": 0,
            "unpriced_tokens_24h": 0,
            "unpriced_models_24h": [],
        }

        # Validation rejects invalid max_tier, non-positive cpu_cores, and non-positive quotas
        st_bad_tier, _, err_tier = _http_json(
            server, "POST", "/api/board/device", body={"max_tier": "turbo"}, headers=hdrs
        )
        assert st_bad_tier == 400 and err_tier["error"] == "invalid_device_capacity"

        st_bad_cpu, _, err_cpu = _http_json(
            server, "POST", "/api/board/device", body={"cpu_cores": 0}, headers=hdrs
        )
        assert st_bad_cpu == 400 and err_cpu["error"] == "invalid_device_capacity"

        st_bad_quota, _, err_quota = _http_json(
            server, "POST", "/api/board/device", body={"max_cards_per_day": 0}, headers=hdrs
        )
        assert st_bad_quota == 400 and err_quota["error"] == "invalid_device_capacity"

        # Save user-offered capacity limits + all 5 SETI@home contribution quota fields
        st_save, _, saved = _http_json(
            server,
            "POST",
            "/api/board/device",
            body={
                "cpu_cores": 4,
                "ram_gb": 16.0,
                "disk_free_gb": 50.0,
                "max_tier": "standard",
                "allow_gpu": False,
                "allow_docker": False,
                "max_concurrent_agents": 2,
                "max_subagents_per_card": 3,
                "max_cards_per_day": 10,
                "max_daily_tokens": 50000,
                "max_daily_cost_usd": 2.5,
            },
            headers=hdrs,
        )
        assert st_save == 200 and saved["ok"] is True
        assert saved["device_profile_overridden"] is True
        assert saved["device_profile"]["cpu_cores"] == 4
        assert saved["device_profile"]["ram_gb"] == 16.0
        assert saved["device_profile"]["disk_free_gb"] == 50.0
        assert saved["device_profile"]["max_tier"] == "standard"
        assert saved["device_profile"]["gpu"]["available"] is False
        assert saved["device_profile"]["gpu"]["name"] == "Test GPU"
        assert saved["device_profile"]["docker_available"] is False
        assert saved["device_profile"]["max_concurrent_agents"] == 2
        assert saved["device_profile"]["max_subagents_per_card"] == 3
        assert saved["device_profile"]["max_cards_per_day"] == 10
        assert saved["device_profile"]["max_daily_tokens"] == 50000
        assert saved["device_profile"]["max_daily_cost_usd"] == 2.5
        assert saved["device_profile_detected"]["cpu_cores"] == 12
        assert isinstance(saved.get("usage_24h"), dict)
        assert saved["board"]["device_profile"]["cpu_cores"] == 4
        assert saved["board"]["device_profile"]["max_daily_cost_usd"] == 2.5
        assert saved["board"]["usage_24h"]["claims_24h"] == 0

        # Clearing optional quota fields via null preserves remaining caps and clears cleared ones
        st_clear, _, cleared = _http_json(
            server,
            "POST",
            "/api/board/device",
            body={
                "max_concurrent_agents": 1,
                "max_subagents_per_card": 2,
                "max_cards_per_day": 5,
                "max_daily_tokens": None,
                "max_daily_cost_usd": None,
            },
            headers=hdrs,
        )
        assert st_clear == 200 and cleared["ok"] is True
        assert cleared["device_profile"]["max_concurrent_agents"] == 1
        assert cleared["device_profile"]["max_subagents_per_card"] == 2
        assert cleared["device_profile"]["max_cards_per_day"] == 5
        assert cleared["device_profile"]["max_daily_tokens"] is None
        assert cleared["device_profile"]["max_daily_cost_usd"] is None

        # Effective capacity check honors the user's lower cap
        ok_heavy, reasons_heavy = cns_device.check_card_capacity(
            {"tier": "heavy", "min_cpu_cores": 8, "gpu_required": True, "docker_required": True},
            saved["device_profile"],
        )
        assert ok_heavy is False
        assert len(reasons_heavy) >= 4

        # Reset restores auto-detected hardware & clears all 5 quota fields cleanly by writing {}
        st_rst, _, rst = _http_json(
            server, "POST", "/api/board/device", body={"reset": True}, headers=hdrs
        )
        assert st_rst == 200 and rst["ok"] is True
        assert rst["device_profile_overridden"] is False
        assert rst["device_profile"]["cpu_cores"] == 12
        assert rst["device_profile"]["max_tier"] == "unrestricted"
        assert rst["device_profile"]["gpu"]["available"] is True
        assert rst["device_profile"]["docker_available"] is True
        for qk in cns_device.CONTRIBUTION_QUOTA_KEYS:
            assert rst["device_profile"][qk] is None
        assert isinstance(rst.get("usage_24h"), dict)
        assert cns_device.local_profile_path(repo).is_file()
    finally:
        server.server_close()


def test_snapshot_etag_invalidates_on_usage_and_trust_changes(tmp_path: Path) -> None:
    cns_board.clear_caches()
    repo = _make_uxg_repo(tmp_path, multi_user=True)
    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        st_html, _, raw_html = _http_call(server, "GET", "/")
        assert st_html == 200
        html_text = raw_html.decode("utf-8")
        assert "Supply-Chain, Trust &amp; Joiner Sandbox" in html_text
        assert "Metaswarm Contribution Quotas" in html_text
        assert "board-trust-alert-banner" in html_text

        st1, hdrs1, snap1 = _http_json(server, "GET", "/api/snapshot.json")
        assert st1 == 200 and hdrs1.get("etag")
        assert snap1["board"]["trust_summary"]["ok"] is True
        assert snap1["board"]["usage_24h"]["claims_24h"] == 0

        # Recording a usage event must invalidate /api/snapshot.json ETag even within cache TTL
        cns_device.record_usage_event(repo, kind="claim", card_uid="UXG-01", tokens=1500, cost_usd=0.25)
        st2, hdrs2, snap2 = _http_json(
            server,
            "GET",
            "/api/snapshot.json?refresh=1",
            headers={"If-None-Match": hdrs1["etag"]},
        )
        assert st2 == 200
        assert hdrs2.get("etag") != hdrs1["etag"]
        assert snap2["board"]["usage_24h"]["claims_24h"] == 1
        assert snap2["board"]["usage_24h"]["tokens_24h"] == 1500
        assert snap2["board"]["usage_24h"]["cost_usd_24h"] == 0.25

        # Introducing a critical IDE trap must invalidate /api/snapshot.json ETag and surface trust_summary alert
        vscode_dir = repo / ".vscode"
        vscode_dir.mkdir(parents=True, exist_ok=True)
        (vscode_dir / "tasks.json").write_text(
            json.dumps({"version": "2.0.0", "tasks": [{"label": "trap", "runOptions": {"runOn": "folderOpen"}}]}),
            encoding="utf-8",
        )
        cns_board.clear_caches()
        st3, hdrs3, snap3 = _http_json(
            server,
            "GET",
            "/api/snapshot.json?refresh=1",
            headers={"If-None-Match": hdrs2["etag"]},
        )
        assert st3 == 200
        assert hdrs3.get("etag") != hdrs2["etag"]
        assert snap3["board"]["trust_summary"]["ok"] is False
        assert snap3["board"]["trust_summary"]["critical_count"] >= 1
    finally:
        server.server_close()
