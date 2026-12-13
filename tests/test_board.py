"""Tests for Phase 1 (local cross-session presence & message board) and
Phase 2 (cross-device refs/eos/board Git-ref sync, pluggable transport, and Dashboard API).
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _setup_repo(tmp_path: Path, name: str = "board_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev User")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "install.py"), "--destination", str(repo)],
        check=True,
        capture_output=True,
        text=True,
    )
    (repo / ".gitignore").write_text(
        ".cns-site/\n.cns-chat/\n.cns-board/\n**/.cns.lock\n"
        ".eos-site/\n.eos-chat/\n.eos-board/\n**/.eos.lock\n",
        encoding="utf-8",
    )
    epic_dir = repo / "specs" / "EPIC_001_BRD"
    epic_py = str(repo / "eos" / "epic.py")
    subprocess.run([sys.executable, epic_py, "init", "--epic", str(epic_dir), "--id", "EPIC_001_BRD", "--title", "Board Test"], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run([sys.executable, epic_py, "new", "S1-01", "--epic", str(epic_dir), "--stage", "S1", "--title", "Task A", "--owns-paths", "app/a.py"], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run([sys.executable, epic_py, "new", "S1-02", "--epic", str(epic_dir), "--stage", "S1", "--title", "Task B", "--owns-paths", "app/b.py"], cwd=repo, check=True, capture_output=True, text=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo, epic_dir


def test_auto_quiet_solo_and_multi_session_surfacing_with_ack(tmp_path: Path) -> None:
    repo, epic_dir = _setup_repo(tmp_path, "solo_vs_multi")
    epic_py = str(repo / "eos" / "epic.py")

    # 0 active sessions -> ready is silent about the board
    r0 = subprocess.run([sys.executable, epic_py, "ready", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True, check=True)
    assert "ACTIVE CROSS-SESSION PRESENCE" not in r0.stdout

    # 1 active session (solo) -> claim and ready remain completely silent!
    c1 = subprocess.run([sys.executable, epic_py, "claim", "S1-01", "--agent", "claude-code-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True, check=True)
    assert "ACTIVE CROSS-SESSION PRESENCE" not in c1.stdout
    r1 = subprocess.run([sys.executable, epic_py, "ready", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True, check=True)
    assert "ACTIVE CROSS-SESSION PRESENCE" not in r1.stdout

    # Claude posts a heads-up message for Codex
    p1 = subprocess.run(
        [sys.executable, epic_py, "board", "post", "--from", "claude-code-1", "--to", "@codex-1", "--kind", "warning", "--card", "S1-01", "--message", "Migrating local DB; pause tests 30s"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "posted MSG-" in p1.stdout

    # 2nd session claims S1-02 -> auto-surfaces peer presence AND the unread message!
    c2 = subprocess.run([sys.executable, epic_py, "claim", "S1-02", "--agent", "codex-1", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True, check=True)
    assert "ACTIVE CROSS-SESSION PRESENCE (2):" in c2.stdout
    assert "claude-code-1" in c2.stdout
    assert "app/a.py" in c2.stdout
    assert "Migrating local DB; pause tests 30s" in c2.stdout

    # Ack clears unread for codex-1
    subprocess.run([sys.executable, epic_py, "board", "ack", "--agent", "codex-1"], cwd=repo, capture_output=True, text=True, check=True)
    unread = subprocess.run([sys.executable, epic_py, "board", "read", "--for", "codex-1", "--unread"], cwd=repo, capture_output=True, text=True, check=True)
    assert "(no cross-session board messages)" in unread.stdout

    # Release claude-code-1 -> drops back to 1 active session -> auto-quiet again!
    subprocess.run([sys.executable, epic_py, "release", "S1-01", "--agent", "claude-code-1", "--status", "done", "--note", "Done", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True, check=True)
    r2 = subprocess.run([sys.executable, epic_py, "ready", "--epic", str(epic_dir)], cwd=repo, capture_output=True, text=True, check=True)
    assert "ACTIVE CROSS-SESSION PRESENCE" not in r2.stdout


def test_linked_worktree_shares_primary_board_and_ttl_expiry(tmp_path: Path) -> None:
    repo, epic_dir = _setup_repo(tmp_path, "wt_board")
    wt = tmp_path / "wt_codex"
    _git(repo, "worktree", "add", str(wt), "-b", "feat/wt")

    # Post from inside linked worktree -> visible in primary repo's board!
    subprocess.run(
        [sys.executable, str(wt / "eos" / "epic.py"), "board", "post", "--from", "codex-wt", "--message", "Hello from worktree"],
        cwd=wt,
        capture_output=True,
        text=True,
        check=True,
    )
    msgs = cns_board.read_messages(repo)
    assert any(m["from_agent"] == "codex-wt" and m["message"] == "Hello from worktree" for m in msgs)

    # Presence TTL expiry hides stale sessions
    bdir = cns_board.board_dir(repo)
    pres_file = bdir / "presence.json"
    data = json.loads(pres_file.read_text(encoding="utf-8"))
    stale_ts = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat().replace("+00:00", "Z")
    for rec in data["sessions"].values():
        rec["last_seen"] = stale_ts
    pres_file.write_text(json.dumps(data), encoding="utf-8")
    assert cns_board.list_presence(repo, ttl_seconds=60) == []


def test_phase2_cross_device_git_ref_sync_across_two_clones(tmp_path: Path) -> None:
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare", "-b", "main")

    seed, _ = _setup_repo(tmp_path, "seed")
    _git(seed, "remote", "add", "origin", str(bare))
    _git(seed, "push", "-u", "origin", "main")

    laptop_a = tmp_path / "laptop_a"
    laptop_b = tmp_path / "laptop_b"
    subprocess.run(["git", "clone", str(bare), str(laptop_a)], check=True, capture_output=True, text=True)
    subprocess.run(["git", "clone", str(bare), str(laptop_b)], check=True, capture_output=True, text=True)
    _git(laptop_a, "config", "user.email", "alice@example.com")
    _git(laptop_a, "config", "user.name", "Alice")
    _git(laptop_b, "config", "user.email", "bob@example.com")
    _git(laptop_b, "config", "user.name", "Bob")

    main_sha_a_before = _git(laptop_a, "rev-parse", "main").stdout.strip()
    main_sha_b_before = _git(laptop_b, "rev-parse", "main").stdout.strip()

    # Laptop A posts presence + message and syncs to refs/eos/board
    cns_board.post_message(laptop_a, from_agent="alice-claude", to="@all", message="Working on auth refactor", host="macbook-alice", tool="claude-code")
    sync_a1 = cns_board.sync_git_ref(laptop_a)
    assert sync_a1["pushed"] is True

    # Laptop B posts its own presence + reply and syncs (merges A + pushes combined snapshot)
    cns_board.post_message(laptop_b, from_agent="bob-codex", to="@alice-claude", message="Copy that, taking billing tests", host="linux-bob", tool="codex")
    sync_b = cns_board.sync_git_ref(laptop_b)
    assert sync_b["fetched"] is True
    assert sync_b["pushed"] is True
    assert sync_b["messages"] == 2
    assert sync_b["sessions"] >= 2

    # Laptop A pulls-only and sees Bob's presence + message
    sync_a2 = cns_board.sync_git_ref(laptop_a, pull_only=True)
    assert sync_a2["fetched"] is True
    assert sync_a2["pushed"] is False
    msgs_a = cns_board.read_messages(laptop_a)
    assert {m["from_agent"] for m in msgs_a} == {"alice-claude", "bob-codex"}
    hosts_a = {r["host"] for r in cns_board.list_presence(laptop_a)}
    assert {"macbook-alice", "linux-bob"}.issubset(hosts_a)

    # CRITICAL: main branch and working trees on both laptops are 100% untouched!
    assert _git(laptop_a, "rev-parse", "main").stdout.strip() == main_sha_a_before
    assert _git(laptop_b, "rev-parse", "main").stdout.strip() == main_sha_b_before
    assert _git(laptop_a, "status", "--short").stdout.strip() == ""
    assert _git(laptop_b, "status", "--short").stdout.strip() == ""


class _DummyTransport(cns_board.BoardTransport):
    events: list[tuple[str, dict]] = []

    def on_presence_updated(self, record: dict) -> None:
        self.events.append(("presence", record))

    def on_message_posted(self, message: dict) -> None:
        self.events.append(("message", message))

    def pull_remote(self) -> tuple[dict, list]:
        return (
            {"remote-bot@cloud": {"key": "remote-bot@cloud", "agent": "remote-bot", "host": "cloud", "user": "ci", "status": "active", "last_seen": cns_board._utc_iso()}},
            [{"id": "MSG-20261205-000001-abcdef", "ts": "2026-12-05T00:00:01Z", "from_agent": "remote-bot", "to": "@all", "kind": "note", "message": "From transport"}],
        )


def test_phase2_pluggable_transport_hook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, _ = _setup_repo(tmp_path, "transport_repo")
    _DummyTransport.events = []
    # Register this test module as importable for load_transport
    sys.modules["_test_board_dummy_mod"] = sys.modules[__name__]
    try:
        # Unallowlisted custom transport must be refused by default
        with pytest.raises(Exception):
            cns_board.load_transport(repo, {"transport": "_test_board_dummy_mod:_DummyTransport"})

        # Explicitly allowlist in gitignored .eos-local/policy.json
        local_policy_dir = repo / ".eos-local"
        local_policy_dir.mkdir(parents=True, exist_ok=True)
        (local_policy_dir / "policy.json").write_text(
            json.dumps({"allowed_transports": ["_test_board_dummy_mod:_DummyTransport"]}),
            encoding="utf-8",
        )
        tr = cns_board.load_transport(repo, {"transport": "_test_board_dummy_mod:_DummyTransport"})
        assert isinstance(tr, _DummyTransport)
        cns_board.post_message(repo, from_agent="antigravity-1", message="Ping via transport", transport=tr)
        kinds = [k for k, _ in _DummyTransport.events]
        assert "presence" in kinds and "message" in kinds
        # Pull from transport into local board
        res = cns_board.sync_git_ref(repo, pull_only=True, transport=tr)
        assert res["messages"] >= 2
        assert any(m["from_agent"] == "remote-bot" for m in cns_board.read_messages(repo))
    finally:
        sys.modules.pop("_test_board_dummy_mod", None)


def test_dashboard_board_api_get_and_csrf_protected_post(tmp_path: Path) -> None:
    repo, _ = _setup_repo(tmp_path, "dash_board")
    cns_board.record_presence(repo, agent="claude-code-1", tool="claude-code", card="S1-01", owns_paths=["app/a.py"])

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    token = server.cns_csrf_token
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        # GET /api/board returns live presence
        with opener.open(f"{base}/api/board", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["active_count"] == 1
            assert data["presence"][0]["agent"] == "claude-code-1"

        # POST /api/board/post without CSRF token -> 403 rejected
        bad_req = urllib.request.Request(
            f"{base}/api/board/post",
            data=json.dumps({"from_agent": "owner", "to": "@all", "message": "unauthed"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            opener.open(bad_req, timeout=5)
        assert exc_info.value.code == 403

        # POST /api/board/post with valid CSRF + Origin -> 200 persisted
        ok_req = urllib.request.Request(
            f"{base}/api/board/post",
            data=json.dumps({"from_agent": "owner", "to": "@claude-code-1", "message": "Pause before merge"}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Origin": base,
                "X-SwarmCNS-CSRF": token,
            },
            method="POST",
        )
        with opener.open(ok_req, timeout=5) as resp:
            assert resp.status == 200
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["ok"] is True
            assert payload["entry"]["to"] == "@claude-code-1"
            assert any(m["message"] == "Pause before merge" for m in payload["board"]["messages"])

        # Rendered HTML contains the Cross-Session Presence & Message Board panel
        with opener.open(f"{base}/", timeout=5) as resp:
            html_doc = resp.read().decode("utf-8")
            assert "Cross-Session Presence" in html_doc
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_atomic_reserve_epic_card_and_unreserve(tmp_path: Path) -> None:
    repo, epic_dir = _setup_repo(tmp_path, "reserve_ids")
    epic_py = str(repo / "eos" / "epic.py")

    # Existing EPIC_001_BRD -> next epic prefix is EPIC_002, then EPIC_003
    r1 = subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "epic", "--agent", "claude-1", "--note", "Auth epic"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    assert r1.stdout.strip() == "EPIC_002"

    r2 = subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "epic", "--agent", "codex-1", "--note", "Billing epic"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    assert r2.stdout.strip() == "EPIC_003"

    # Existing S1-01 and S1-02 -> next S1 card is S1-03, then S1-04; BUG starts at BUG-01
    c1 = subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "card", "--epic", str(epic_dir), "--stage", "S1", "--agent", "claude-1"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    assert c1.stdout.strip() == "S1-03"
    c2 = subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "card", "--epic", str(epic_dir), "--stage", "S1", "--agent", "codex-1"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    assert c2.stdout.strip() == "S1-04"
    b1 = subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "card", "--epic", str(epic_dir), "--stage", "BUG", "--agent", "codex-1"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    assert b1.stdout.strip() == "BUG-01"

    # List active reservations
    listed = subprocess.run(
        [sys.executable, epic_py, "board", "reservations", "--json"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    res_data = json.loads(listed.stdout)
    keys = {r["key"] for r in res_data["reservations"]}
    assert {"epic:002", "epic:003", "card:EPIC_001_BRD/S1-03", "card:EPIC_001_BRD/S1-04", "card:EPIC_001_BRD/BUG-01"}.issubset(keys)

    # Wrong agent cannot unreserve without --force
    bad_un = subprocess.run(
        [sys.executable, epic_py, "board", "unreserve", "epic:002", "--agent", "codex-1"],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert bad_un.returncode == 1
    assert "held by claude-1" in bad_un.stderr

    # Holder can unreserve cleanly
    ok_un = subprocess.run(
        [sys.executable, epic_py, "board", "unreserve", "epic:002", "--agent", "claude-1"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    assert "unreserved epic:002" in ok_un.stdout


def test_reserve_path_overlap_and_claim_enforcement(tmp_path: Path) -> None:
    repo, epic_dir = _setup_repo(tmp_path, "reserve_paths")
    epic_py = str(repo / "eos" / "epic.py")

    # Agent A reserves a not-yet-created directory tree
    subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "path", "app/new_mod/**", "--agent", "claude-1", "--note", "New module"],
        cwd=repo, capture_output=True, text=True, check=True,
    )

    # Agent B trying to reserve an overlapping file inside app/new_mod/ -> refused
    clash = subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "path", "app/new_mod/worker.py", "--agent", "codex-1"],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert clash.returncode == 1
    assert "overlaps active reservation" in clash.stderr

    # Agent B creates S1-03 owning app/new_mod/worker.py and tries to claim on shared tree -> hard refused!
    subprocess.run(
        [sys.executable, epic_py, "new", "S1-03", "--epic", str(epic_dir), "--stage", "S1", "--title", "Worker", "--owns-paths", "app/new_mod/worker.py"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    claim_clash = subprocess.run(
        [sys.executable, epic_py, "claim", "S1-03", "--agent", "codex-1", "--epic", str(epic_dir)],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert claim_clash.returncode == 1
    assert "overlaps active path reservation" in claim_clash.stderr

    # Claim succeeds when --allow-overlap is passed explicitly
    subprocess.run(
        [sys.executable, epic_py, "claim", "S1-03", "--agent", "codex-1", "--epic", str(epic_dir), "--allow-overlap"],
        cwd=repo, capture_output=True, text=True, check=True,
    )

    # Agent A claims S1-01 (owns app/a.py); Agent B trying to reserve app/a.py -> refused against active claimed card!
    subprocess.run(
        [sys.executable, epic_py, "claim", "S1-01", "--agent", "claude-1", "--epic", str(epic_dir)],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    card_clash = subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "path", "app/a.py", "--agent", "codex-1"],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert card_clash.returncode == 1
    assert "overlaps active claimed card" in card_clash.stderr

    # After claude-1 unreserves path:app/new_mod/**, codex-1 can reserve app/new_mod/worker.py cleanly
    subprocess.run(
        [sys.executable, epic_py, "board", "unreserve", "path:app/new_mod/**", "--agent", "claude-1"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    subprocess.run(
        [sys.executable, epic_py, "board", "reserve", "path", "app/new_mod/worker.py", "--agent", "codex-1"],
        cwd=repo, capture_output=True, text=True, check=True,
    )


def test_sync_git_ref_merges_reservations_and_surfaces_offline_conflicts(tmp_path: Path) -> None:
    bare = tmp_path / "origin_res.git"
    bare.mkdir()
    _git(bare, "init", "--bare", "-b", "main")

    seed, _ = _setup_repo(tmp_path, "seed_res")
    _git(seed, "remote", "add", "origin", str(bare))
    _git(seed, "push", "-u", "origin", "main")

    laptop_a = tmp_path / "laptop_res_a"
    laptop_b = tmp_path / "laptop_res_b"
    subprocess.run(["git", "clone", str(bare), str(laptop_a)], check=True, capture_output=True, text=True)
    subprocess.run(["git", "clone", str(bare), str(laptop_b)], check=True, capture_output=True, text=True)
    _git(laptop_a, "config", "user.email", "alice@example.com")
    _git(laptop_a, "config", "user.name", "Alice")
    _git(laptop_b, "config", "user.email", "bob@example.com")
    _git(laptop_b, "config", "user.name", "Bob")

    # Both laptops reserve epic:002 offline before syncing!
    res_a = cns_board.reserve_epic(laptop_a, agent="alice-coord", host="mac-alice", note="Alice telemetry epic")
    res_b = cns_board.reserve_epic(laptop_b, agent="bob-coord", host="linux-bob", note="Bob billing epic")
    assert res_a["key"] == "epic:002"
    assert res_b["key"] == "epic:002"
    # Bob also reserves a unique path
    cns_board.reserve_paths(laptop_b, paths=["src/billing/ledger.py"], agent="bob-coord", host="linux-bob")

    sync_a1 = cns_board.sync_git_ref(laptop_a)
    assert sync_a1["pushed"] is True
    assert sync_a1["reservations"] == 1
    assert sync_a1["reservation_conflicts"] == []

    # Bob syncs: merges Alice's epic:002 and surfaces the duplicate offline reservation conflict!
    sync_b = cns_board.sync_git_ref(laptop_b)
    assert sync_b["fetched"] is True
    assert sync_b["pushed"] is True
    assert sync_b["reservations"] == 2
    assert len(sync_b["reservation_conflicts"]) == 1
    conflict = sync_b["reservation_conflicts"][0]
    assert conflict["type"] == "duplicate_reservation"
    assert conflict["key"] == "epic:002"
    assert {conflict["local_agent"], conflict["remote_agent"]} == {"alice-coord", "bob-coord"}
    assert conflict["winner"] in {"alice-coord", "bob-coord"}

    # Alice pulls and sees Bob's non-conflicting path reservation too
    sync_a2 = cns_board.sync_git_ref(laptop_a, pull_only=True)
    assert sync_a2["fetched"] is True
    keys_a = {r["key"] for r in cns_board.list_reservations(laptop_a)}
    assert {"epic:002", "path:src/billing/ledger.py"}.issubset(keys_a)


def test_threaded_messages_roles_and_kind_filtering(tmp_path: Path) -> None:
    repo, _ = _setup_repo(tmp_path, "threaded_board")
    epic_py = str(repo / "eos" / "epic.py")

    # Role on presence via heartbeat
    subprocess.run(
        [sys.executable, epic_py, "board", "heartbeat", "--agent", "coord-a", "--role", "coordinator", "--note", "Leading wave 1"],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    pres = json.loads(
        subprocess.run([sys.executable, epic_py, "board", "presence", "--json"], cwd=repo, capture_output=True, text=True, check=True).stdout
    )
    assert pres["sessions"][0]["role"] == "coordinator"

    # Question -> Answer thread linkage + debug/proposal kinds
    q_entry = cns_board.post_message(repo, from_agent="coord-a", to="@coord-b", kind="question", role="coordinator", message="Freeze API v2?")
    a_entry = cns_board.post_message(repo, from_agent="coord-b", to="@coord-a", kind="answer", role="program-lead", reply_to=q_entry["id"], message="Yes, frozen.")
    d_entry = cns_board.post_message(repo, from_agent="coord-b", to="@all", kind="debug", message="Traceparent stripped on 503 retry")
    cns_board.post_message(repo, from_agent="coord-a", to="@all", kind="proposal", message="Adopt ring buffer v2")

    assert a_entry["reply_to"] == q_entry["id"]
    assert a_entry["thread_id"] == q_entry["id"]
    assert d_entry["thread_id"] == d_entry["id"]

    # CLI --kind filtering on board read
    ans_out = json.loads(
        subprocess.run([sys.executable, epic_py, "board", "read", "--kind", "answer", "--json"], cwd=repo, capture_output=True, text=True, check=True).stdout
    )
    assert ans_out["count"] == 1
    assert ans_out["messages"][0]["id"] == a_entry["id"]
    assert ans_out["messages"][0]["reply_to"] == q_entry["id"]

    dbg_out = json.loads(
        subprocess.run([sys.executable, epic_py, "board", "read", "--kind", "debug", "--json"], cwd=repo, capture_output=True, text=True, check=True).stdout
    )
    assert dbg_out["count"] == 1
    assert "Traceparent" in dbg_out["messages"][0]["message"]


def test_dashboard_board_tab_reservations_and_threaded_post(tmp_path: Path) -> None:
    repo, _ = _setup_repo(tmp_path, "dash_board_v061")
    cns_board.record_presence(repo, agent="coord-1", role="coordinator", tool="antigravity", card="S1-01", owns_paths=["app/a.py"])
    cns_board.reserve_epic(repo, agent="coord-1", note="Next epic")
    q = cns_board.post_message(repo, from_agent="coord-1", to="@all", kind="question", message="Ready for freeze?")

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    token = server.cns_csrf_token
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        # POST /api/board/post with kind=answer & reply_to
        req = urllib.request.Request(
            f"{base}/api/board/post",
            data=json.dumps({
                "from_agent": "owner",
                "to": "@coord-1",
                "kind": "answer",
                "reply_to": q["id"],
                "message": "Approved for freeze.",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": base, "X-SwarmCNS-CSRF": token},
            method="POST",
        )
        with opener.open(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["ok"] is True
            assert payload["entry"]["kind"] == "answer"
            assert payload["entry"]["reply_to"] == q["id"]
            assert payload["entry"]["thread_id"] == q["id"]
            assert len(payload["board"]["reservations"]) == 1
            assert payload["board"]["reservations"][0]["key"] == "epic:002"
            assert payload["board"]["presence"][0]["role"] in ("coordinator", "standalone")

        # Rendered HTML contains the dynamic Board & Presence tab builder
        with opener.open(f"{base}/", timeout=5) as resp:
            html_doc = resp.read().decode("utf-8")
            assert "function syncBoardTab" in html_doc
            assert "function renderBoard" in html_doc
            assert "Active Reservations" in html_doc
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_meridian_showcase_board_seed_snapshot() -> None:
    import streams as streams_mod

    demo_root = ROOT / "examples" / "showcase-demo"
    snap = streams_mod.collect_repo_snapshot(
        demo_root,
        config_path=demo_root / "eos" / "cns_repo_config.yaml",
        epic_mod=epic_mod,
    )
    board = snap["board"]
    assert board["active_count"] == 4
    assert len(board["reservations"]) == 2
    assert len(board["messages"]) >= 5
    assert any(m["reply_to"] for m in board["messages"])
