"""Tests for EPIC_003_SYN Wave 1 board/config layer:
- cns_config.load_reclaim_config() and cns_config.can_manage_team()
- queue_revs.json monotonic sequence & post_queue_change_directive() (S1-02)
- solo-swarm owner-message blind spot, control.json v2 check-ins & watch_board() (S2-01)
- unified paths_overlap() & archive_board() guards + archive_watermark_ts (S2-03)
- serverless 10-min invites, Leader kick/revoke, ingest enforcement & custom-ref verified_sig (S2-04)
"""

from __future__ import annotations

import hashlib
import json
import shutil
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
    )


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_home = tmp_path / "_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.delenv(cns_config.CONFIG_ENV_VAR, raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()


def _init_repo(
    tmp_path: Path,
    name: str = "repo",
    *,
    team_yaml: str = "",
    remote_url: str | None = None,
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(
        ".eos-board/\n.eos-local/\n.eos-site/\n.eos-chat/\n**/.eos.lock\n",
        encoding="utf-8",
    )
    cfg_lines = [
        "repo_id: test-syn-board",
        "brief:",
        "  footer_template: portable",
    ]
    if team_yaml:
        cfg_lines.append(team_yaml.rstrip())
    (repo / "eos" / "cns_repo_config.yaml").write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    if remote_url:
        _git(repo, "remote", "add", "origin", remote_url)
    cns_board.clear_caches()
    return repo


def _multi_user_team_yaml(*, messaging_policy: str = "all_authorized", require_signed_board: bool = False) -> str:
    return (
        "team:\n"
        "  mode: multi_user\n"
        "  leader: alice\n"
        f"  messaging_policy: {messaging_policy}\n"
        f"  require_signed_board: {'true' if require_signed_board else 'false'}\n"
        "  allowed_signers_file: eos/allowed_signers\n"
        "  members:\n"
        "    - uid: u-alice\n"
        "      handle: alice\n"
        "      role: leader\n"
        "      git_emails: [alice@example.com]\n"
        "    - uid: u-bob\n"
        "      handle: bob\n"
        "      role: member\n"
        "      git_emails: [bob@example.com]\n"
        "    - uid: u-carol\n"
        "      handle: carol\n"
        "      role: contributor\n"
        "      git_emails: [carol@example.com]\n"
        "    - uid: u-dave\n"
        "      handle: dave\n"
        "      role: observer\n"
        "      git_emails: [dave@example.com]\n"
    )


# ---------------------------------------------------------------------------
# 1. cns_config: load_reclaim_config & can_manage_team
# ---------------------------------------------------------------------------


def test_load_reclaim_config_defaults_and_overrides() -> None:
    expected_defaults = {
        "auto_reclaim_enabled": False,
        "idle_timeout_minutes": 60,
        "blocking_timeout_minutes": 30,
        "max_blocking_claim_minutes": None,
        "local_stall_minutes": 20,
        "retry_loop_threshold": 5,
        "local_dirty_action": "block",
        "remote_uncommitted_action": "todo",
        "boost_blocking_priority": True,
        "notify_board": True,
    }
    assert cns_config.load_reclaim_config(None) == expected_defaults
    assert cns_config.load_reclaim_config({}) == expected_defaults
    assert cns_config.load_reclaim_config({"reclaim": {}}) == expected_defaults

    custom = cns_config.load_reclaim_config({
        "reclaim": {
            "auto_reclaim_enabled": True,
            "idle_timeout_minutes": 45,
            "blocking_timeout_minutes": 15,
            "max_blocking_claim_minutes": 120,
            "local_stall_minutes": 10,
            "retry_loop_threshold": 3,
            "local_dirty_action": "todo",
            "remote_uncommitted_action": "block",
            "boost_blocking_priority": False,
            "notify_board": False,
        }
    })
    assert custom == {
        "auto_reclaim_enabled": True,
        "idle_timeout_minutes": 45,
        "blocking_timeout_minutes": 15,
        "max_blocking_claim_minutes": 120,
        "local_stall_minutes": 10,
        "retry_loop_threshold": 3,
        "local_dirty_action": "todo",
        "remote_uncommitted_action": "block",
        "boost_blocking_priority": False,
        "notify_board": False,
    }

    # Invalid values fall back safely
    bad = cns_config.load_reclaim_config({
        "reclaim": {
            "idle_timeout_minutes": -5,
            "max_blocking_claim_minutes": 0,
            "local_dirty_action": "invalid",
            "remote_uncommitted_action": "bogus",
        }
    })
    assert bad["idle_timeout_minutes"] == 1
    assert bad["max_blocking_claim_minutes"] is None
    assert bad["local_dirty_action"] == "block"
    assert bad["remote_uncommitted_action"] == "todo"


def test_can_manage_team() -> None:
    assert cns_config.can_manage_team("leader") is True
    assert cns_config.can_manage_team(" LEADER ") is True
    assert cns_config.can_manage_team("member") is False
    assert cns_config.can_manage_team("contributor") is False
    assert cns_config.can_manage_team("observer") is False
    assert cns_config.can_manage_team("") is False


# ---------------------------------------------------------------------------
# 2. S1-02: queue_revs.json & post_queue_change_directive
# ---------------------------------------------------------------------------


def test_queue_revs_lock_free_read_monotonic_bump_and_directive(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_repo(tmp_path, "queue_revs_repo")

    assert cns_board.read_queue_seq(repo, "EPIC_001_APP") == 0
    assert cns_board.bump_queue_seq(repo, "EPIC_001_APP") == 1
    assert cns_board.bump_queue_seq(repo, "EPIC_001_APP") == 2
    assert cns_board.bump_queue_seq(repo, "EPIC_002_SEC") == 1

    # Verify lock-free read_queue_seq never calls board_lock
    def _forbid_lock(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("read_queue_seq must NOT acquire board_lock")

    monkeypatch.setattr(cns_board, "board_lock", _forbid_lock)
    assert cns_board.read_queue_seq(repo, "EPIC_001_APP") == 2
    assert cns_board.read_queue_seq(repo, "EPIC_002_SEC") == 1

    monkeypatch.undo()
    entry = cns_board.post_queue_change_directive(
        repo,
        epic_id="EPIC_001_APP",
        summary="Moved S1-04 to #1 above S1-03",
        queue_rev="q2:abcd1234",
        by_handle="owner",
        card_id="S1-04",
    )
    assert entry["kind"] == "directive"
    assert entry["sender_type"] == "human_owner"
    assert entry["priority"] == "high"
    assert entry["epic"] == "EPIC_001_APP"
    assert entry["card"] == "S1-04"
    assert entry["queue_rev"] == "q2:abcd1234"
    assert "q2:abcd1234" in entry["message"]
    assert cns_board.list_presence(repo) == []


# ---------------------------------------------------------------------------
# 3. S2-01: Solo blind spot, control.json v2, check-ins, and watch_board()
# ---------------------------------------------------------------------------


def test_solo_swarm_owner_directive_surfacing_and_ack(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "solo_surfacing")

    # Solo agent active with normal peer message -> stays quiet when for_agent omitted
    cns_board.record_presence(repo, agent="solo-worker", status="active", epic="EPIC_001_APP", card="S1-01")
    cns_board.post_message(repo, from_agent="solo-worker", message="Routine progress", priority="normal")
    quiet = cns_board.active_peer_summary(repo)
    assert quiet["active_count"] == 1
    assert quiet["should_surface"] is False
    assert cns_board.format_peer_banner(quiet) == []

    # Owner posts high-priority directive -> MUST surface even when active_count <= 1 and for_agent is omitted!
    cns_board.post_queue_change_directive(
        repo,
        epic_id="EPIC_001_APP",
        summary="Prioritize S1-02 before S1-03",
        queue_rev="q1:deadbeef",
        card_id="S1-02",
    )
    surfaced = cns_board.active_peer_summary(repo)
    assert surfaced["active_count"] == 1
    assert surfaced["should_surface"] is True
    assert len(surfaced["priority_directives"]) == 1
    assert surfaced["priority_directives"][0]["sender_type"] == "human_owner"

    banner_lines = cns_board.format_peer_banner(surfaced)
    banner = "\n".join(banner_lines)
    assert "📣 OWNER PRIORITY DIRECTIVES (1):" in banner
    assert "Prioritize S1-02 before S1-03" in banner
    # Priority banner appears above normal peer presence/chatter
    assert banner.index("📣 OWNER PRIORITY DIRECTIVES") < banner.index("ACTIVE CROSS-SESSION PRESENCE")
    assert "CROSS-SESSION BOARD MESSAGES" not in banner  # not duplicated

    # Also surfaces when 0 active sessions exist
    cns_board.record_presence(repo, agent="solo-worker", status="released")
    zero_summary = cns_board.active_peer_summary(repo)
    assert zero_summary["active_count"] == 0
    assert zero_summary["should_surface"] is True

    # Acking clears the surfaced directive
    cns_board.ack_messages(repo, agent="solo-worker")
    after_ack = cns_board.active_peer_summary(repo)
    assert after_ack["should_surface"] is False
    assert after_ack["priority_directives"] == []


def test_control_v2_pause_human_prompts_and_checkins(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "pause_checkins")
    cns_board.record_presence(repo, agent="coord-1", status="active", epic="EPIC_001_APP", card="S1-01")

    pause_res = cns_board.pause_board(repo, message="Need architecture check", by="owner")
    ctrl = pause_res["control"]
    assert ctrl["schema_version"] == 2
    assert ctrl["paused"] is True
    assert ctrl["paused_by_role"] == "leader"
    assert ctrl["pause_epoch"] == 1
    assert ctrl["checkins"] == {}
    assert ctrl["revoked_members"] == []
    assert "verified_sig" in ctrl

    # Human prompt while paused NEVER lifts pause, stamps high priority + requires_checkin + last_owner_prompt_id
    prompt = cns_board.post_message(
        repo,
        from_agent="owner",
        to="@all",
        kind="question",
        message="Did S1-01 touch auth middleware?",
    )
    assert prompt["sender_type"] == "human_owner"
    assert prompt["priority"] == "high"
    assert prompt["pause_epoch"] == 1
    assert prompt["requires_checkin"] is True

    ctrl_after_prompt = cns_board.get_control_state(repo)
    assert ctrl_after_prompt["paused"] is True
    assert ctrl_after_prompt["last_owner_prompt_id"] == prompt["id"]

    # Non-check-in agent message kinds like 'proposal' are blocked while paused
    with pytest.raises(cns_board.BoardPausedError, match="METASWARM PAUSED"):
        cns_board.post_message(repo, from_agent="coord-1", kind="proposal", message="Start S1-02 anyway")

    # Allowed kinds while paused: checkin, answer, question, escalation
    cns_board.post_message(repo, from_agent="coord-1", kind="answer", reply_to=prompt["id"], message="No auth edits")
    cns_board.post_message(repo, from_agent="coord-1", kind="question", message="Should we hold tests?")
    cns_board.post_message(repo, from_agent="coord-1", kind="escalation", to="@owner", message="Need decision")

    # Paused presence status is allowed and remains visible
    pres = cns_board.record_presence(repo, agent="coord-1", status="paused", card="S1-01", note="Holding at epoch 1")
    assert pres["status"] == "paused"
    assert len(cns_board.list_presence(repo)) == 1

    # Check-in updates control.checkins keyed by BOTH session_key AND user_handle/agent
    chk = cns_board.post_message(
        repo,
        from_agent="coord-1",
        kind="checkin",
        reply_to=prompt["id"],
        card="S1-01",
        host="mac1",
        session_id="sess-abcdef123456",
        user="alice",
        message="Holding cleanly on S1-01; no auth edits made.",
    )
    ctrl_chk = cns_board.get_control_state(repo)
    assert ctrl_chk["paused"] is True
    checkins = ctrl_chk["checkins"]
    assert "alice/coord-1" in checkins
    assert "alice/coord-1@mac1:sess-abcdef1" in checkins
    rec = checkins["alice/coord-1"]
    assert rec["agent"] == "coord-1"
    assert rec["user_handle"] == "alice"
    assert rec["pause_epoch"] == 1
    assert rec["replied_to_msg_id"] == prompt["id"]
    assert rec["state"] == "paused"
    assert rec["card"] == "S1-01"
    assert "Holding cleanly" in rec["summary"]
    assert rec["updated_at"] == chk["ts"]


def test_watch_board_stat_gated_events_and_restart_inheritance(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_repo(tmp_path, "watch_board_repo")
    cns_board.pause_board(repo, message="Holding for review", by="owner")

    # 1. Timeout returns exit 11 and spawns ZERO subprocesses inside the polling loop
    orig_subproc = cns_board.subprocess.run

    def _forbid_subproc(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("watch_board must not spawn subprocesses inside polling loop")

    # First resolve root normally, then guard subprocess.run during watch_board polling
    cns_board.board_dir(repo)
    monkeypatch.setattr(cns_board.subprocess, "run", _forbid_subproc)
    code_to, payload_to = cns_board.watch_board(repo, agent="coord-1", timeout_seconds=0.08, poll_interval=0.02)
    monkeypatch.setattr(cns_board.subprocess, "run", orig_subproc)
    assert code_to == 11
    assert payload_to["event"] == "STILL_PAUSED_TIMEOUT"
    assert payload_to["paused"] is True
    assert "PAUSE STILL ACTIVE" in payload_to["reminder"]

    # 2. Mid-watch human prompt wakes watch_board with exit 10
    def _post_prompt_soon() -> None:
        time.sleep(0.05)
        cns_board.post_message(repo, from_agent="owner", kind="question", message="Status on worker 2?")

    t1 = threading.Thread(target=_post_prompt_soon, daemon=True)
    t1.start()
    code_prompt, payload_prompt = cns_board.watch_board(repo, agent="coord-1", timeout_seconds=2.0, poll_interval=0.02)
    t1.join(timeout=2)
    assert code_prompt == 10
    assert payload_prompt["event"] == "OWNER_PROMPT_WHILE_PAUSED"
    assert payload_prompt["paused"] is True
    assert payload_prompt["prompt_message"]["message"] == "Status on worker 2?"
    assert "PAUSE STILL ACTIVE" in payload_prompt["reminder"]

    # 3. After checkin, a restarted/compacted agent calling watch_board(since_msg_id=None)
    # inherits replied_to_msg_id from control.checkins and does NOT re-trigger exit 10 on the same prompt
    prompt_id = payload_prompt["prompt_message"]["id"]
    cns_board.post_message(
        repo,
        from_agent="coord-1",
        kind="checkin",
        reply_to=prompt_id,
        message="Worker 2 idle and holding.",
    )
    code_reenter, payload_reenter = cns_board.watch_board(
        repo, agent="coord-1", timeout_seconds=0.06, poll_interval=0.02, since_msg_id=None
    )
    assert code_reenter == 11
    assert payload_reenter["event"] == "STILL_PAUSED_TIMEOUT"

    # 4. Mid-watch resume_board wakes watch_board with exit 0
    def _resume_soon() -> None:
        time.sleep(0.05)
        cns_board.resume_board(repo, message="All clear, proceed!", by="owner")

    t2 = threading.Thread(target=_resume_soon, daemon=True)
    t2.start()
    code_res, payload_res = cns_board.watch_board(repo, agent="coord-1", timeout_seconds=2.0, poll_interval=0.02)
    t2.join(timeout=2)
    assert code_res == 0
    assert payload_res["event"] == "RESUMED"
    assert payload_res["paused"] is False
    assert payload_res["resume_message"] == "All clear, proceed!"


# ---------------------------------------------------------------------------
# 4. S2-03: Unified paths_overlap() & Archive Guards + Watermark
# ---------------------------------------------------------------------------


def test_unified_paths_overlap_globs_and_case() -> None:
    # Prefix-glob vs suffix-glob in overlapping directory/extension
    assert cns_board.paths_overlap("src/a*.py", "src/*_test.py") is True
    assert cns_board.paths_overlap("src/*_test.py", "src/a*.py") is True
    assert cns_board.paths_overlap("src/*/foo.py", "src/bar/*.py") is True
    assert cns_board.paths_overlap("src/**/a*.py", "src/sub/*_test.py") is True

    # Disjoint globs must remain False
    assert cns_board.paths_overlap("src/a*.py", "src/b*.py") is False
    assert cns_board.paths_overlap("src/*.py", "src/*.js") is False
    assert cns_board.paths_overlap("src/*/foo.py", "docs/bar/*.py") is False

    # Case sensitivity flag
    assert cns_board.paths_overlap("SRC/Foo.py", "src/foo.py", case_insensitive=True) is True
    assert cns_board.paths_overlap("SRC/Foo.py", "src/foo.py", case_insensitive=False) is False


def test_archive_board_guards_and_watermark_anti_resurrection(tmp_path: Path) -> None:
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare")

    clone_a = _init_repo(tmp_path, "arc_a")
    _git(clone_a, "remote", "add", "origin", str(bare))
    _git(clone_a, "push", "-u", "origin", "main")

    clone_b = tmp_path / "arc_b"
    subprocess.run(["git", "clone", str(bare), str(clone_b)], check=True, capture_output=True, text=True)
    _git(clone_b, "config", "user.name", "Remote Dev")
    _git(clone_b, "config", "user.email", "remote@example.com")

    # Guard 1: Refuses while paused unless force=True
    cns_board.pause_board(clone_a, message="Paused for check", by="owner")
    with pytest.raises(cns_board.BoardPolicyError, match="pause is active"):
        cns_board.archive_board(clone_a, reason="Try while paused")
    cns_board.resume_board(clone_a, message="Resumed", by="owner")

    # Guard 2: Refuses while unread escalation exists unless force=True or acked
    esc = cns_board.post_message(clone_a, from_agent="coord-1", to="@owner", kind="escalation", message="Need owner ruling")
    with pytest.raises(cns_board.BoardPolicyError, match="unread escalation"):
        cns_board.archive_board(clone_a, reason="Try with unread escalation")

    # Ack by owner clears escalation guard
    cns_board.ack_messages(clone_a, agent="owner", up_to_id=esc["id"])

    # Guard 3: Refuses when pending_moderation items exist unless force=True
    bdir_a = cns_board.board_dir(clone_a)
    mod_data = cns_board._load_moderation_unlocked(bdir_a)
    mod_data["items"]["MSG-MOD-1"] = {
        "id": "MSG-MOD-1",
        "item_id": "MSG-MOD-1",
        "approval_state": "pending_moderation",
        "message": "Pending item",
    }
    cns_board._save_moderation_unlocked(bdir_a, mod_data)
    with pytest.raises(cns_board.BoardPolicyError, match="pending_moderation"):
        cns_board.archive_board(clone_a, reason="Try with pending moderation")

    # Clear pending moderation, sync to clone_b BEFORE archiving on clone_a
    cns_board._save_moderation_unlocked(bdir_a, {"schema_version": 1, "items": {}})
    cns_board.sync_git_ref(clone_a)
    cns_board.sync_git_ref(clone_b, pull_only=True)
    assert len(cns_board.read_messages(clone_b)) >= 2

    # Archive on clone_a -> persists monotonic archive_watermark_ts in index.json
    arc_res = cns_board.archive_board(clone_a, reason="Clean slate", archived_by="owner")
    assert arc_res["ok"] is True
    watermark = cns_board.get_archive_watermark(clone_a)
    assert watermark != ""

    # Even if clone_b pushes its stale unarchived messages back onto refs/eos/board,
    # clone_a MUST drop all messages with ts <= archive_watermark_ts on sync!
    cns_board.sync_git_ref(clone_b)
    cns_board.sync_git_ref(clone_a, pull_only=True)
    assert cns_board.read_messages(clone_a) == []

    # Direct _merge_messages unit check: messages at or before watermark are dropped; newer survive
    old_msg = {"id": "MSG-OLD", "ts": watermark, "from_agent": "bob", "message": "stale"}
    future_ts = cns_board._utc_iso(cns_board._utc_now() + timedelta(seconds=30))
    new_msg = {"id": "MSG-NEW", "ts": future_ts, "from_agent": "bob", "message": "fresh"}
    merged = cns_board._merge_messages([], [old_msg, new_msg], repo_root=clone_a)
    assert [m["id"] for m in merged] == ["MSG-NEW"]


# ---------------------------------------------------------------------------
# 5. S2-04: Serverless 10-min invites, Leader kick/revoke & custom-ref verified_sig
# ---------------------------------------------------------------------------


def test_serverless_invites_redeem_accept_and_single_use(tmp_path: Path) -> None:
    team_yaml = _multi_user_team_yaml()
    repo = _init_repo(tmp_path, "invite_repo", team_yaml=team_yaml)

    # Non-leader cannot create invite
    with pytest.raises(cns_board.BoardPolicyError, match="Only team leader"):
        cns_board.create_invite(repo, github_username="eve-gh", role="member", by_handle="bob")

    # Leader creates invite -> plaintext token NEVER written to disk
    inv = cns_board.create_invite(repo, github_username="@eve-gh", role="contributor", handle="eve", ttl_seconds=600, by_handle="alice")
    assert inv["token"].startswith("eos-invite://v1/")
    assert inv["invite_uri"] == inv["token"]
    assert "team join eos-invite://v1/" in inv["cli_command"]

    invites_disk = (cns_board.board_dir(repo) / "invites.json").read_text(encoding="utf-8")
    assert inv["token"] not in invites_disk
    stored = json.loads(invites_disk)["invites"][inv["invite_id"]]
    assert stored["token_hash"] == hashlib.sha256(inv["token"].encode("utf-8")).hexdigest()
    assert stored["status"] == "pending"

    assert len(cns_board.list_invites(repo)) == 1

    # Tampered token rejected
    with pytest.raises(cns_board.InviteError):
        cns_board.redeem_invite(repo, inv["token"][:-4] + "ZZZZ")

    # Redeem with raw b64 token OR full URI works; writes 0600 identity.json
    raw_b64 = inv["token"][len("eos-invite://v1/"):]
    ssh_pub = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEVFRUVFRUVFRUVFRUVFRUVFRUVFRUVFRUVFRUVFRUVF eve@example.com"
    redeemed = cns_board.redeem_invite(repo, raw_b64, ssh_pub_key=ssh_pub)
    assert redeemed["status"] == "join_requested"
    assert redeemed["ssh_pub_key"] == ssh_pub

    ident_path = cns_config.resolve_repo_state_dir(repo, ".cns-local") / "identity.json"
    assert ident_path.is_file()
    assert stat.S_IMODE(ident_path.stat().st_mode) == 0o600
    ident_obj = json.loads(ident_path.read_text(encoding="utf-8"))
    assert ident_obj["handle"] == "eve"
    assert ident_obj["role"] == "contributor"

    # Re-redeeming already-redeemed invite fails
    with pytest.raises(cns_board.InviteError, match="not pending"):
        cns_board.redeem_invite(repo, inv["token"])

    # Non-leader cannot accept invite join
    with pytest.raises(cns_board.BoardPolicyError, match="Only team leader"):
        cns_board.accept_invite_join(repo, inv["invite_id"], by_handle="bob")

    # Leader accepts invite join -> marks accepted, registers user, updates allowed_signers
    accepted = cns_board.accept_invite_join(repo, inv["invite_id"], by_handle="alice")
    assert accepted["accepted"] is True
    assert accepted["handle"] == "eve"
    assert accepted["allowed_signers_updated"] is True
    assert f"eve {ssh_pub}" in (repo / "eos" / "allowed_signers").read_text(encoding="utf-8")
    assert cns_board._find_registry_user(cns_board.load_user_registry(repo), handle="eve") is not None

    # Single-use: second accept fails
    with pytest.raises(cns_board.InviteError, match="already accepted"):
        cns_board.accept_invite_join(repo, inv["invite_id"], by_handle="alice")

    # Expired invite fails loudly
    inv2 = cns_board.create_invite(repo, github_username="frank-gh", handle="frank", ttl_seconds=60, by_handle="alice")
    bdir = cns_board.board_dir(repo)
    inv_data = cns_board._load_invites_unlocked(bdir)
    inv_data["invites"][inv2["invite_id"]]["expires_at"] = cns_board._utc_iso(
        cns_board._utc_now() - timedelta(minutes=5)
    )
    cns_board._save_invites_unlocked(bdir, inv_data)
    assert all(r["invite_id"] != inv2["invite_id"] for r in cns_board.list_invites(repo, include_expired=False))
    assert any(r["invite_id"] == inv2["invite_id"] for r in cns_board.list_invites(repo, include_expired=True))
    with pytest.raises(cns_board.InviteError, match="expired"):
        cns_board.redeem_invite(repo, inv2["token"])


def test_leader_revoke_member_strips_signers_reservations_and_blocks_sync_ingest(tmp_path: Path) -> None:
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare")

    team_yaml = _multi_user_team_yaml()
    alice_repo = _init_repo(
        tmp_path,
        "alice_clone",
        team_yaml=team_yaml,
        remote_url=str(bare),
    )
    (alice_repo / "eos" / "allowed_signers").write_text(
        "u-alice ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAliceKey\n"
        "u-bob ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBobKey\n",
        encoding="utf-8",
    )
    _git(alice_repo, "add", "eos/allowed_signers")
    _git(alice_repo, "commit", "-m", "add signers")
    _git(alice_repo, "push", "-u", "origin", "main")

    bob_repo = tmp_path / "bob_clone"
    subprocess.run(["git", "clone", str(bare), str(bob_repo)], check=True, capture_output=True, text=True)
    _git(bob_repo, "config", "user.name", "Bob Member")
    _git(bob_repo, "config", "user.email", "bob@example.com")

    # Bob creates a reservation and posts a message and pushes his shard
    cns_board.reserve_paths(bob_repo, paths=["src/bob_file.py"], agent="bob-cli", user="bob")
    cns_board.post_message(bob_repo, from_agent="bob-cli", user="bob", message="Bob pre-revoke note")
    cns_board.sync_git_ref(bob_repo, user_handle="bob", verify_signatures=False)

    # Non-leader cannot revoke
    with pytest.raises(cns_board.BoardPolicyError, match="Only team leader"):
        cns_board.revoke_member(alice_repo, "carol", by_handle="bob")

    # Alice pulls Bob's reservation, then revokes Bob
    cns_board.sync_git_ref(alice_repo, user_handle="alice", pull_only=True, verify_signatures=False)
    assert any(r["user"] == "bob" for r in cns_board.list_reservations(alice_repo))

    rev = cns_board.revoke_member(alice_repo, "bob", by_handle="alice", reason="Left team")
    assert rev["revoked"] is True
    assert rev["handle"] == "bob"
    assert rev["removed_reservations"] >= 1
    assert "u-bob" not in (alice_repo / "eos" / "allowed_signers").read_text(encoding="utf-8")
    assert all(r.get("user") != "bob" for r in cns_board.list_reservations(alice_repo))

    ctrl_a = cns_board.get_control_state(alice_repo)
    assert any(r["handle"] == "bob" for r in ctrl_a["revoked_members"])
    assert any("REVOKED MEMBER bob" in m["message"] for m in cns_board.read_messages(alice_repo, fence=False))

    # Alice pushes control ref; Bob posts a new message & reservation and pushes his user shard
    cns_board.sync_git_ref(alice_repo, user_handle="alice", verify_signatures=False)
    cns_board.post_message(bob_repo, from_agent="bob-cli", user="bob", message="Rogue post after kick")
    cns_board.reserve_paths(bob_repo, paths=["src/rogue.py"], agent="bob-cli", user="bob")
    cns_board.sync_git_ref(bob_repo, user_handle="bob", verify_signatures=False)

    # When Alice pulls, Bob's revoked shard is quarantined & ignored!
    pull_res = cns_board.sync_git_ref(alice_repo, user_handle="alice", pull_only=True, verify_signatures=False)
    assert pull_res["quarantined_count"] >= 1
    assert all("Rogue post after kick" not in m["message"] for m in cns_board.read_messages(alice_repo, fence=False))
    assert all(r.get("user") != "bob" for r in cns_board.list_reservations(alice_repo))

    # Test github_access_url formatting with GitHub origin
    _git(alice_repo, "remote", "set-url", "origin", "git@github.com:example-org/example-repo.git")
    rev2 = cns_board.revoke_member(alice_repo, "carol", by_handle="alice", reason="Cleanup")
    assert rev2["github_access_url"] == "https://github.com/example-org/example-repo/settings/access"


@pytest.mark.skipif(shutil.which("ssh-keygen") is None, reason="ssh-keygen unavailable")
def test_custom_ref_sync_stamps_control_verified_sig(tmp_path: Path) -> None:
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare")

    repo_a = _init_repo(tmp_path, "custom_a")
    repo_b = _init_repo(tmp_path, "custom_b")

    key_path = tmp_path / "alice_signing_key"
    subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-f", str(key_path)], check=True, capture_output=True)
    pub_line = key_path.with_suffix(".pub").read_text(encoding="utf-8").strip()

    for r in (repo_a, repo_b):
        (r / "eos" / "allowed_signers").write_text(f"alice@example.com {pub_line}\n", encoding="utf-8")
        _git(r, "add", "eos/allowed_signers")
        _git(r, "commit", "-m", "signers")
        _git(r, "remote", "add", "origin", str(bare))

    _git(repo_a, "push", "-u", "origin", "main")
    _git(repo_a, "config", "gpg.format", "ssh")
    _git(repo_a, "config", "user.signingkey", str(key_path))
    _git(repo_a, "config", "commit.gpgsign", "true")

    cns_board.pause_board(repo_a, message="Signed custom ref pause", by="owner", post_broadcast=False)
    cns_board.sync_git_ref(repo_a, ref="refs/eos/custom")

    cns_board.sync_git_ref(repo_b, ref="refs/eos/custom", pull_only=True, verify_signatures=True)
    ctrl_b = cns_board.get_control_state(repo_b)
    assert ctrl_b["paused"] is True
    assert ctrl_b["verified_sig"] is True
