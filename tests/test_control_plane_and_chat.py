"""Tests for v0.3.0 Human Control Plane, Claimed-Card Lock, Owner Inbox, and Guardrailed Agentic Chat."""

from __future__ import annotations

import http.client
import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_control
import cns_site
import epic
import streams


def _make_control_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "ctrl_repo"
    repo.mkdir()
    (repo / ".git").mkdir()

    cns_dir = repo / "eos"
    cns_dir.mkdir()
    cfg_path = cns_dir / "cns_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: ctrl-demo\n"
        "approval_authority: Nova\n"
        "epic_id:\n"
        "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$\n"
        "  allow_lowercase_folder: false\n"
        "  logical_id_map: {}\n"
        "push_policy: no_push\n"
        "worktree:\n"
        "  enabled: false\n"
        "validate:\n"
        "  worktree_check: false\n"
        "  plugins: []\n"
        "render:\n"
        "  plugins: []\n"
        "brief:\n"
        "  footer_template: portable\n"
        "tool_path: eos/epic.py\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Build Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs/IN-PROCESS\n"
        "  - id: ideas\n"
        "    title: Ideas Backlog\n"
        "    kind: epic_stream\n"
        "    category: ideas\n"
        "    path: specs/DEFERRED/EPIC_049_IDE\n"
        "  - id: watchlist\n"
        "    title: Watchlist\n"
        "    kind: markdown_table\n"
        "    category: watchlist\n"
        "    path: notes/WATCHLIST.md\n",
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_CTL"
    epic.init_epic(ep_dir, "EPIC_001_CTL", "Control Plane Epic", light=False, scope="Test priority, hold, lock, inbox.")
    ep = epic.load_epic(ep_dir)

    epic.new_card(ep, "S1-01", "Done base card", "S1", None, None, None, None, [], [], [], [], "Base.", status="done")
    epic.new_card(ep, "S1-02", "Active worker task", "S1", None, None, None, None, ["S1-01"], [], [], [], "Actively running.", status="todo")
    epic.set_status(ep, "S1-02", "in_progress", "Worker claimed card", agent="hydrogen-worker-1")
    epic.new_card(ep, "S1-03", "Unclaimed ready A", "S1", None, None, None, None, ["S1-01"], [], [], [], "Ready A.", status="todo")
    epic.new_card(ep, "S1-04", "Unclaimed ready B", "S1", None, None, None, None, ["S1-01"], [], [], [], "Ready B.", status="todo")
    epic.set_status(ep, "S1-04", "todo", "Needs owner input", awaiting="owner", question="Ship feature flag off by default?")
    epic.render_epic(ep)

    ide_dir = repo / "specs" / "DEFERRED" / "EPIC_049_IDE"
    epic.init_epic(ide_dir, "EPIC_049_IDE", "Ideas Backlog", light=False, scope="Ideas.")
    ide_ep = epic.load_epic(ide_dir)
    epic.new_card(ide_ep, "IDE-01", "Initial idea", "IDE", None, None, None, None, [], [], [], [], "Idea 1.", status="deferred")

    notes = repo / "notes"
    notes.mkdir()
    (notes / "WATCHLIST.md").write_text(
        "# Watchlist\n\n"
        "| Item | Category | URL | Verdict | Notes |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| **AlphaTool** | CLI | https://example.com | Watch | Initial |\n",
        encoding="utf-8",
    )

    return repo, cfg_path


def test_priority_and_hold_affect_epic_ready_and_claimed_cards_reject_direct_edits(tmp_path):
    repo, _cfg = _make_control_repo(tmp_path)
    ep = epic.load_epic(repo / "specs" / "IN-PROCESS" / "EPIC_001_CTL")

    # S1-04 has awaiting="owner" so default ready_cards() shields it; include_awaiting=True includes both in order
    cards, _ = epic.load_cards(ep)
    assert [c.id for c in epic.ready_cards(cards)] == ["S1-03"]
    assert [c.id for c in epic.ready_cards(cards, include_awaiting=True)] == ["S1-03", "S1-04"]

    # Reprioritize S1-04 to P1 -> S1-04 moves to top of ready queue (when awaiting included)!
    epic.set_card_priority(ep, "S1-04", 1, note="Urgent")
    cards, _ = epic.load_cards(ep)
    assert [c.id for c in epic.ready_cards(cards, include_awaiting=True)] == ["S1-04", "S1-03"]

    # Hold S1-04 -> excluded from ready queue even with include_awaiting=True and flagged in brief!
    epic.set_card_hold(ep, "S1-04", True, reason="Wait for legal")
    cards, _ = epic.load_cards(ep)
    assert [c.id for c in epic.ready_cards(cards, include_awaiting=True)] == ["S1-03"]
    brief = epic.build_brief(ep, "S1-04")
    assert "HOLD ACTIVE" in brief and "Wait for legal" in brief

    # Done card with historical agent metadata is NOT actively claimed
    epic.set_status(ep, "S1-01", "done", "Finished by worker", agent="historical-worker")
    cards, _ = epic.load_cards(ep)
    assert epic.is_card_claimed(cards["S1-01"]) is False
    assert epic.claimed_by(cards["S1-01"]) is None

    # Standing CRM card with status in_progress (ongoing human outreach, no agent) is NOT agent-locked
    epic.new_card(
        ep, "CRM-01", "Partner Outreach", "CRM", None, None, None, "owner",
        [], [], [], [], "Active outreach.", status="in_progress", org="Acme",
    )
    cards, _ = epic.load_cards(ep)
    assert epic.is_card_claimed(cards["CRM-01"]) is False

    # Claimed card S1-02 MUST refuse direct priority or hold mutations!
    before_bytes = (ep.work / "S1-02.md").read_bytes()
    with pytest.raises(epic.CardClaimedError, match="hydrogen-worker-1"):
        epic.set_card_priority(ep, "S1-02", 1)
    with pytest.raises(epic.CardClaimedError, match="hydrogen-worker-1"):
        epic.set_card_hold(ep, "S1-02", True, reason="stop")
    assert (ep.work / "S1-02.md").read_bytes() == before_bytes

    # Owner Inbox queues cleanly and surfaces in brief, state, and checkpoint
    entry = epic.append_owner_inbox(ep, message="Keep API backwards compatible", kind="directive", card_id="S1-02")
    assert entry["status"] == "pending"
    brief_02 = epic.build_brief(ep, "S1-02")
    assert "Pending Owner Inbox Directives" in brief_02
    assert "Keep API backwards compatible" in brief_02

    state_auto = epic.render_state_auto(ep, cards)
    assert "Pending Owner Inbox (1)" in state_auto
    assert "On hold (1)" in state_auto

    epic.ack_owner_inbox(ep, entry["id"], by="coordinator", note="Applied in wave 2")
    assert [e for e in epic.load_owner_inbox(ep) if e["status"] == "pending"] == []


def test_writable_server_csrf_claimed_lock_follow_on_and_agentic_chat(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    repo, cfg_path = _make_control_repo(tmp_path)

    server = cns_site.create_live_server(
        repo,
        host="127.0.0.1",
        port=0,
        config_path=cfg_path,
        writable=True,
        epic_mod=epic,
    )
    port = server.server_address[1]
    csrf = server.cns_csrf_token
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def _post(path: str, payload: dict, *, token: str | None = csrf, origin: str | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["X-SwarmCNS-CSRF"] = token
        if origin is not None:
            headers["Origin"] = origin
        conn.request("POST", path, body=json.dumps(payload).encode("utf-8"), headers=headers)
        resp = conn.getresponse()
        body = json.loads(resp.read().decode("utf-8"))
        status = resp.status
        conn.close()
        return status, body

    try:
        # 1. Missing CSRF -> 403
        st, body = _post("/api/action", {"action": "set_priority", "payload": {}}, token="wrong")
        assert st == 403 and body["error"] == "invalid_csrf"

        # 2. Cross-origin -> 403
        st, body = _post("/api/action", {"action": "set_priority", "payload": {}}, origin="https://evil.example")
        assert st == 403 and body["error"] == "invalid_origin"

        # 3. Direct mutation on claimed card S1-02 -> 409 card_claimed_by_agent
        st, body = _post(
            "/api/action",
            {"action": "set_hold", "payload": {"epic_id": "EPIC_001_CTL", "card_id": "S1-02", "hold": True}},
        )
        assert st == 409
        assert body["error"] == "card_claimed_by_agent"
        assert body["claimed_by"] == "hydrogen-worker-1"

        # 4. Adding a Follow-On Task after claimed card S1-02 -> 200 OK!
        st, body = _post(
            "/api/action",
            {
                "action": "add_follow_on",
                "payload": {"epic_id": "EPIC_001_CTL", "after_card_id": "S1-02", "title": "Add mobile QA pass"},
            },
        )
        assert st == 200 and body["ok"] is True
        assert body["result"]["card_id"] == "S1-05"
        s105 = next(i for i in body["snapshot"]["items"] if i["id"] == "S1-05")
        assert "EPIC_001_CTL/S1-02" in s105["depends_on"]
        assert body["snapshot"]["meta"]["counts"]["owner_inbox_pending"] >= 1

        # 5. Reordering unclaimed cards S1-04 above S1-03 -> 200 OK and reflected in snapshot
        st, body = _post(
            "/api/action",
            {
                "action": "reorder_cards",
                "payload": {"epic_id": "EPIC_001_CTL", "dragged_card_id": "S1-04", "ordered_card_ids": ["S1-04", "S1-03"]},
            },
        )
        assert st == 200 and body["ok"] is True
        s104 = next(i for i in body["snapshot"]["items"] if i["id"] == "S1-04")
        s103 = next(i for i in body["snapshot"]["items"] if i["id"] == "S1-03")
        assert s104["priority"] < s103["priority"]

        # 6. Answering awaiting question on S1-04 -> clears awaiting & records in inbox
        st, body = _post(
            "/api/action",
            {
                "action": "answer_awaiting",
                "payload": {"epic_id": "EPIC_001_CTL", "card_id": "S1-04", "answer": "Yes, default off."},
            },
        )
        assert st == 200
        s104_after = next(i for i in body["snapshot"]["items"] if i["id"] == "S1-04")
        assert s104_after["awaiting"] == ""

        # 7. Agentic Chat: asking what is claimed
        st, chat = _post("/api/chat", {"message": "What cards are claimed right now?"})
        assert st == 200 and chat["provider"] == "local"
        assert "S1-02" in chat["reply"] and "hydrogen-worker-1" in chat["reply"]

        # 8. Agentic Chat: asking to hold claimed card S1-02 -> refuses direct hold, proposes inbox directive!
        st, chat = _post("/api/chat", {"message": "Hold S1-02"})
        assert st == 200
        assert "cannot directly hold" in chat["reply"].lower()
        assert len(chat["proposals"]) == 1
        assert chat["proposals"][0]["action"] == "queue_inbox"

        # 9. Agentic Chat: asking to add an idea -> proposes quick_capture_card in EPIC_049_IDE -> approve & apply!
        st, chat = _post("/api/chat", {"message": "Add idea: Evaluate local embedding cache"})
        assert st == 200 and len(chat["proposals"]) == 1
        prop = chat["proposals"][0]
        assert prop["action"] == "quick_capture_card"
        assert prop["payload"]["epic_id"] == "EPIC_049_IDE"
        st, applied = _post("/api/action", {"action": prop["action"], "payload": prop["payload"]})
        assert st == 200 and applied["result"]["card_id"] == "IDE-02"

        # 10. Agentic Chat: adding to watchlist -> proposes add_watchlist_row -> approve & apply!
        st, chat = _post("/api/chat", {"message": "Add to watchlist: BetaProxy https://betaproxy.dev"})
        assert st == 200 and len(chat["proposals"]) == 1
        wprop = chat["proposals"][0]
        assert wprop["action"] == "add_watchlist_row"
        st, applied = _post("/api/action", {"action": wprop["action"], "payload": wprop["payload"]})
        assert st == 200
        assert "BetaProxy" in (repo / "notes" / "WATCHLIST.md").read_text(encoding="utf-8")
    finally:
        server.shutdown()
        server.server_close()


def test_session_auto_capture_and_live_transcript_peek_with_secret_redaction(tmp_path, monkeypatch):
    repo, cfg_path = _make_control_repo(tmp_path)
    ep = epic.load_epic(repo / "specs" / "IN-PROCESS" / "EPIC_001_CTL")

    # Simulate an Antigravity agent claiming S1-03 inside an Antigravity shell
    brain_dir = tmp_path / "ag_brain"
    conv_id = "conv-1234-abcd-5678"
    log_dir = brain_dir / conv_id / ".system_generated" / "logs"
    log_dir.mkdir(parents=True)
    (log_dir / "transcript.jsonl").write_text(
        json.dumps({"role": "assistant", "timestamp": "2026-12-02T19:00:00Z", "text": "Running unit tests with token sk-supersecret1234567890"}) + "\n"
        + json.dumps({"role": "tool", "timestamp": "2026-12-02T19:01:00Z", "toolSummary": "Pytest passed 42/42"}) + "\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", conv_id)
    monkeypatch.setenv("CNS_ANTIGRAVITY_BRAIN_DIR", str(brain_dir))

    epic.set_status(ep, "S1-03", "in_progress", "Started work", agent="w-auto", chat_title="EOS Upgrade Swarm")
    cards, _ = epic.load_cards(ep)
    assert cards["S1-03"].opt("session_tool") == "antigravity"
    assert cards["S1-03"].opt("session_id") == conv_id
    assert cards["S1-03"].opt("chat_title") == "EOS Upgrade Swarm"
    assert epic.validate_card_schema(cards["S1-03"]) == []

    # Serve and fetch /api/transcript?uid=EPIC_001_CTL/S1-03
    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, config_path=cfg_path, epic_mod=epic)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/api/transcript?uid=EPIC_001_CTL/S1-03&limit=10")
        resp = conn.getresponse()
        data = json.loads(resp.read().decode("utf-8"))
        assert resp.status == 200
        assert data["available"] is True
        assert data["session_tool"] == "antigravity"
        assert data["session_id"] == conv_id
        assert data["chat_title"] == "EOS Upgrade Swarm"
        assert len(data["events"]) == 2
        assert "sk-supersecret" not in data["events"][0]["summary"]
        assert "[REDACTED]" in data["events"][0]["summary"]
        assert "Pytest passed 42/42" in data["events"][1]["summary"]
        conn.close()
    finally:
        server.shutdown()
        server.server_close()

    # Path traversal session_id rejected cleanly
    assert cns_control._resolve_transcript_file("antigravity", "../../../etc/passwd") is None

    # --clear-agent clears active agent lock while keeping session_id available for post-run transcript lookup
    epic.set_status(ep, "S1-03", "done", "Finished", clear_agent=True)
    cards, _ = epic.load_cards(ep)
    assert cards["S1-03"].opt("agent") is None
    assert epic.is_card_claimed(cards["S1-03"]) is False
    assert cards["S1-03"].opt("session_id") == conv_id
