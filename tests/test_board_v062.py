"""Regression & integration tests for EOS v0.6.2:
- Settings modal openDialogSafe bug fix
- Board snapshot_hash auto-refresh & board_hash parity
- Post-release handoff presence preservation & Recently Completed roster
- Non-destructive rolling board archives (.eos-board/archive/<epic>/board-NNN.jsonl + index.json)
- Below-the-fold pagination & cross-archive search (CLI + HTTP API)
- Emergency Pause / Resume control (CLI + claim/reserve enforcement + HTTP API + refs/eos/board sync)
- Board-aware EOS Chat Assistant + CNS_ASSISTANT_KNOWLEDGE.md + version parity + install.py bundling
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import epic  # noqa: E402
import cns_board  # noqa: E402
import cns_control  # noqa: E402
import cns_site  # noqa: E402
from cns_version import CNS_VERSION  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# test\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _init_epic_with_cards(repo: Path) -> Path:
    ep_dir = repo / "specs" / "EPIC_001_APP"
    epic.init_epic(ep_dir, "EPIC_001_APP", "App Test Epic", light=False, scope="Test epic")
    ep = epic.load_epic(ep_dir)
    epic.new_card(ep, "S1-01", "First task", "S1", None, None, None, None, [], [], [], [], "Scope 1", owns_paths=["src/a.py"])
    epic.new_card(ep, "S1-02", "Second task", "S1", None, None, None, None, [], [], [], [], "Scope 2", owns_paths=["src/b.py"])
    epic.render_epic(ep)
    return ep_dir


def _http_json(url: str, *, method: str = "GET", body: dict | None = None, csrf: str | None = None) -> tuple[int, dict]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if csrf is not None:
        headers["X-SwarmCNS-CSRF"] = csrf
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with opener.open(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_settings_modal_has_no_undefined_open_dialog_safe():
    app_js = (FRAMEWORK / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert "openDialogSafe" not in app_js
    assert "function openSettingsModal()" in app_js
    idx = app_js.index("function openSettingsModal()")
    end_idx = app_js.index("async function loadChatState", idx)
    snippet = app_js[idx:end_idx]
    assert "inspectorDialog.showModal()" in snippet


def test_version_and_assistant_knowledge_parity_and_install(tmp_path: Path):
    knowledge = (FRAMEWORK / "CNS_ASSISTANT_KNOWLEDGE.md").read_text(encoding="utf-8")
    assert f"**SwarmCNS Version:** `{CNS_VERSION}`" in knowledge
    assert ".eos-board/archive/index.json" in knowledge or ".cns-board/archive/index.json" in knowledge

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(r"^##\s+([0-9]+\.[0-9]+\.[0-9]+)\s+—", changelog, re.MULTILINE)
    assert m is not None and m.group(1) == CNS_VERSION

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"v{CNS_VERSION}" in readme

    # Fresh install + upgrade copy CNS_ASSISTANT_KNOWLEDGE.md and cns_version.py
    dest = tmp_path / "consumer"
    target = install_mod.install(dest)
    assert (target / "CNS_ASSISTANT_KNOWLEDGE.md").is_file()
    assert (target / "cns_version.py").is_file()
    res = install_mod.upgrade(dest)
    assert res["target"] == target
    assert (target / "CNS_ASSISTANT_KNOWLEDGE.md").is_file()


def test_post_release_handoff_preserves_released_and_owner_not_active(tmp_path: Path):
    repo = _init_git_repo(tmp_path / "repo")
    ep_dir = _init_epic_with_cards(repo)
    ep = epic.load_epic(ep_dir)

    epic.claim_card(ep, "S1-01", agent="antigravity-s1-coord")
    epic.release_card(ep, "S1-01", agent="antigravity-s1-coord", status="done", note="107/107 tests green")

    # Posting final completion handoff after release must NOT flip session back to active
    cns_board.post_message(
        repo,
        from_agent="antigravity-s1-coord",
        to="@all",
        kind="handoff",
        epic="EPIC_001_APP",
        card="S1-01",
        message="S1-01 complete and released!",
    )
    # Human posting from Dashboard must NOT show up as an active agent session
    cns_board.post_message(
        repo,
        from_agent="owner",
        to="@all",
        kind="note",
        tool="dashboard",
        message="Great work team!",
    )

    snap = cns_board.collect_board_snapshot(repo)
    assert snap["active_count"] == 0
    assert snap["presence"] == []
    assert len(snap["recently_completed"]) == 1
    comp = snap["recently_completed"][0]
    assert comp["agent"] == "antigravity-s1-coord"
    assert comp["last_card"] == "S1-01"
    assert comp["status"] == "released"


def test_rolling_board_archive_pagination_search_and_confirm_reset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    repo = _init_git_repo(tmp_path / "repo")
    monkeypatch.setattr(cns_board, "MAX_BOARD_MESSAGES", 5)

    for i in range(1, 9):
        cns_board.post_message(
            repo,
            from_agent="coord-a",
            to="@all",
            kind="note",
            epic="EPIC_001_APP",
            card="S1-01",
            message=f"Milestone message #{i} with token_{i}",
        )

    # Auto-rollover moved oldest messages to .cns-board/archive/EPIC_001_APP/board-NNN.jsonl
    archives = cns_board.list_archives(repo)
    assert len(archives) >= 1
    assert archives[0]["epic"] == "EPIC_001_APP"
    assert (repo / ".cns-board" / "archive" / "index.json").is_file()

    # Search finds token_1 in archive AND token_8 in active stream
    hits_old = cns_board.search_messages(repo, "token_1", include_archive=True)
    assert len(hits_old) == 1
    assert hits_old[0]["source"].startswith("board-")

    hits_new = cns_board.search_messages(repo, "token_8", include_archive=True)
    assert len(hits_new) == 1
    assert hits_new[0]["source"] == "active"

    # Below-the-fold metadata accurately reports older messages + archived chunks
    meta = cns_board.read_messages_with_meta(repo, limit=2, offset=0)
    assert meta["returned"] == 2
    assert meta["older_below_fold"] == 3
    assert meta["next_offset"] == 2
    assert meta["archived_chunks"] >= 1
    assert meta["archived_messages"] >= 3

    page2 = cns_board.read_messages_with_meta(repo, limit=2, offset=meta["next_offset"])
    assert len(page2["messages"]) == 2
    assert page2["messages"][-1]["id"] != meta["messages"][0]["id"]

    # Manual non-destructive archive preserves active session & reservations, clears released
    cns_board.record_presence(repo, agent="coord-active", status="active", epic="EPIC_001_APP", card="S1-02")
    cns_board.record_presence(repo, agent="coord-done", status="released", epic="EPIC_001_APP", card="S1-01")
    cns_board.reserve_epic(repo, agent="coord-active", note="Hold next epic")

    res = cns_board.archive_board(repo, reason="Starting Phase 2", archived_by="owner", clear_released_presence=True)
    assert res["ok"] is True
    assert res["archived_messages"] == 5
    assert res["cleared_released_sessions"] == 1
    assert res["remaining_active_sessions"] == 2  # coord-a + coord-active
    assert res["remaining_reservations"] == 1

    after = cns_board.collect_board_snapshot(repo)
    assert after["total_messages"] == 0
    assert after["active_count"] == 2
    assert after["recently_completed"] == []
    assert len(after["reservations"]) == 1
    assert len(after["archives"]) >= 2

    # CLI archive without --confirm must fail non-zero
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "board", "archive", "--repo", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "--confirm" in proc.stderr


def test_emergency_pause_resume_blocks_claims_reserves_and_syncs_git_ref(tmp_path: Path):
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare")

    clone_a = _init_git_repo(tmp_path / "clone_a")
    _git(clone_a, "remote", "add", "origin", str(bare))
    _git(clone_a, "push", "-u", "origin", "main")
    ep_dir_a = _init_epic_with_cards(clone_a)
    ep_a = epic.load_epic(ep_dir_a)

    clone_b = tmp_path / "clone_b"
    subprocess.run(["git", "clone", str(bare), str(clone_b)], capture_output=True, text=True, check=True)
    _git(clone_b, "config", "user.name", "Remote Dev")
    _git(clone_b, "config", "user.email", "remote@example.com")

    # Claim S1-01 before pause
    epic.claim_card(ep_a, "S1-01", agent="coord-a")

    # Activate emergency pause
    pause_res = cns_board.pause_board(clone_a, message="Hold for schema review", by="owner")
    assert pause_res["control"]["paused"] is True
    assert pause_res["broadcast"]["kind"] == "warning"

    # Solo summary MUST surface the pause banner immediately
    summary = cns_board.active_peer_summary(clone_a)
    assert summary["should_surface"] is True
    banner = "\n".join(cns_board.format_peer_banner(summary))
    assert "METASWARM PAUSED BY OWNER" in banner
    assert "Hold for schema review" in banner

    # New claim on S1-02 is hard-refused while paused
    with pytest.raises(epic.CnsError, match="METASWARM PAUSED"):
        epic.claim_card(ep_a, "S1-02", agent="coord-b")

    # Active holder expanding owns_paths on its OWN already-claimed card is still allowed to finish cleanly
    epic.claim_card(ep_a, "S1-01", agent="coord-a", owns_paths=["src/a_helper.py"])

    # New reservations are hard-refused while paused
    with pytest.raises(cns_board.BoardPausedError, match="METASWARM PAUSED"):
        cns_board.reserve_epic(clone_a, agent="coord-b")
    with pytest.raises(cns_board.BoardPausedError, match="METASWARM PAUSED"):
        cns_board.reserve_paths(clone_a, paths=["src/new.py"], agent="coord-b")

    # Cross-device refs/eos/board sync propagates pause state to clone_b!
    sync_a = cns_board.sync_git_ref(clone_a)
    assert sync_a["paused"] is True
    sync_b = cns_board.sync_git_ref(clone_b, pull_only=True)
    assert sync_b["paused"] is True
    assert cns_board.get_control_state(clone_b)["reason"] == "Hold for schema review"

    # Resume unlocks claims and reservations
    cns_board.resume_board(clone_a, message="Schema approved — continue!", by="owner")
    assert cns_board.get_control_state(clone_a)["paused"] is False
    epic.claim_card(ep_a, "S1-02", agent="coord-b")
    res_ep = cns_board.reserve_epic(clone_a, agent="coord-b")
    assert res_ep["resource"] == "EPIC_002"


def test_dashboard_snapshot_hash_api_routes_and_board_aware_chat(tmp_path: Path):
    repo = _init_git_repo(tmp_path / "repo")
    _init_epic_with_cards(repo)

    snap1 = streams.collect_repo_snapshot(repo, epic_mod=epic)
    assert snap1["meta"]["cns_version"] == CNS_VERSION
    hash1 = snap1["meta"]["snapshot_hash"]

    # Posting a board message MUST change snapshot_hash so live Auto-Refresh detects it!
    cns_board.post_message(
        repo,
        from_agent="coord-a",
        to="@all",
        kind="proposal",
        epic="EPIC_001_APP",
        card="S1-01",
        message="Proposing FrozenWidget schema with 10 fields",
    )
    # Per EPIC_004_UXG S2-01, board_hash is decoupled from snapshot_hash so live board chatter/heartbeats
    # refresh the Board panel via /api/board without tearing down active non-board tabs.
    snap2 = streams.collect_repo_snapshot(repo, epic_mod=epic)
    assert snap2["meta"]["snapshot_hash"] == hash1
    assert snap2["board"]["board_hash"] != snap1["board"]["board_hash"]

    # Archive it so we can test archived board chat search & HTTP routes
    cns_board.archive_board(repo, reason="Wave 1 done", archived_by="owner")

    # Board-aware $0 local chat sees version, archives, and archived message content
    snap3 = streams.collect_repo_snapshot(repo, epic_mod=epic)
    r_ver = cns_control.handle_chat_message(repo, snap3, "What version of EOS is this?", writable=True)
    assert CNS_VERSION in r_ver["reply"]

    r_arc = cns_control.handle_chat_message(repo, snap3, "Where are the board archives?", writable=True)
    assert ".cns-board/archive/index.json" in r_arc["reply"]
    assert "board-001" in r_arc["reply"]

    r_hit = cns_control.handle_chat_message(repo, snap3, "FrozenWidget", writable=True)
    assert "FrozenWidget" in r_hit["reply"]
    assert "board-001" in r_hit["reply"]

    r_pause = cns_control.handle_chat_message(repo, snap3, "Pause all swarms: waiting on API decision", writable=True)
    assert len(r_pause["proposals"]) == 1
    assert r_pause["proposals"][0]["action"] == "pause_board"
    exec_res = cns_control.execute_action(repo, snap3, "pause_board", r_pause["proposals"][0]["payload"], epic_mod=epic)
    assert exec_res["ok"] is True
    assert cns_board.get_control_state(repo)["paused"] is True

    # Context builder for BYO-LLM includes live board, archive hits, cns_version, and knowledge
    ctx = cns_control._build_relevant_context(snap3, "FrozenWidget", board_hits=cns_board.search_messages(repo, "FrozenWidget"))
    assert ctx["cns_version"] == CNS_VERSION
    assert "board" in ctx
    assert "cns_assistant_knowledge" in ctx
    assert ctx["relevant_board_and_archive_hits"][0]["source"] == "board-001"

    # Spin up live writable HTTP server and exercise v0.6.2 endpoints
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    port = srv.server_address[1]
    csrf = srv.cns_csrf_token
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        st, settings = _http_json(f"{base}/api/settings")
        assert st == 200 and "providers" in settings

        st, srch = _http_json(f"{base}/api/board/search?q=FrozenWidget&include_archive=1")
        assert st == 200 and srch["count"] == 1

        st, arc_data = _http_json(f"{base}/api/board/archive?id=board-001")
        assert st == 200 and len(arc_data["messages"]) == 1

        st, res_resume = _http_json(f"{base}/api/board/resume", method="POST", body={"message": "All clear"}, csrf=csrf)
        assert st == 200 and res_resume["control"]["paused"] is False

        st, res_pause = _http_json(f"{base}/api/board/pause", method="POST", body={"message": "Quick check"}, csrf=csrf)
        assert st == 200 and res_pause["control"]["paused"] is True

        # Archive without confirm -> 400
        st, err_arc = _http_json(f"{base}/api/board/archive", method="POST", body={"reason": "test"}, csrf=csrf)
        assert st == 400 and err_arc["error"] == "confirmation_required"

        # Archive while paused without force -> 409 archive_blocked (S2-03 archive safety guard)
        st, blk_arc = _http_json(f"{base}/api/board/archive", method="POST", body={"confirm": True, "reason": "Clean reset"}, csrf=csrf)
        assert st == 409 and blk_arc["error"] == "archive_blocked"

        # Archive with confirm + force while paused -> 200
        st, ok_arc = _http_json(f"{base}/api/board/archive", method="POST", body={"confirm": True, "force": True, "reason": "Clean reset"}, csrf=csrf)
        assert st == 200 and ok_arc["ok"] is True
    finally:
        srv.shutdown()
        srv.server_close()
