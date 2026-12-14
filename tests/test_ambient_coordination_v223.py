"""Tests for SwarmCNS v2.2.3 Ambient Cross-Chat Discovery, Pre-Edit Overlap Guard & Single-Spokesperson Arbitration."""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
HOOKS_DIR = ROOT / "plugins" / "antigravity-swarmcns" / "hooks"
HOOKS_JSON = ROOT / "plugins" / "antigravity-swarmcns" / "hooks.json"
BOARD_POLL_PY = HOOKS_DIR / "cns_board_poll.py"
EDIT_GUARD_PY = HOOKS_DIR / "cns_edit_guard.py"
TLA_DIR = ROOT / "formal" / "tla"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import cns_ambient  # noqa: E402
import cns_board  # noqa: E402
import cns_mandates  # noqa: E402
import run_tlc  # noqa: E402


def _make_cns_repo(tmp_path: Path, name: str = "repo", *, legacy_board: bool = False) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    bname = ".eos-board" if legacy_board else ".cns-board"
    (repo / bname).mkdir(parents=True, exist_ok=True)
    (repo / bname / "messages.jsonl").write_text("", encoding="utf-8")
    (repo / "src" / "auth").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "auth" / "login.py").write_text("def login():\n    return True\n", encoding="utf-8")
    (repo / "docs").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "readme.md").write_text("# Docs\n", encoding="utf-8")
    return repo


def _run_hook_subprocess(
    script: Path,
    payload: dict | str,
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
) -> dict:
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        [sys.executable, str(script)],
        input=raw,
        cwd=str(cwd),
        env=merged_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip() or "{}")


# ---------------------------------------------------------------------------
# 1. Pure stdlib & hygiene AST ratchets
# ---------------------------------------------------------------------------


def test_ambient_module_and_hooks_pure_stdlib_hygiene() -> None:
    amb_path = FRAMEWORK / "cns_ambient.py"
    assert amb_path.is_file()
    tree = ast.parse(amb_path.read_text(encoding="utf-8"), filename=str(amb_path))
    imported: set[str] = set()
    calls: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                calls.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                calls.add(node.func.attr)

    banned_imports = {
        "urllib",
        "http",
        "socket",
        "ssl",
        "requests",
        "httpx",
        "aiohttp",
        "subprocess",
        "shutil",
        "pickle",
        "modules",
    }
    assert not (imported & banned_imports), f"Forbidden import(s) in cns_ambient.py: {imported & banned_imports}"
    assert not (calls & {"eval", "exec", "unlink", "rmtree"}), f"Forbidden call(s) in cns_ambient.py: {calls}"

    # Both hook scripts must be executable and strictly pure stdlib.
    for hook_path in (BOARD_POLL_PY, EDIT_GUARD_PY):
        assert hook_path.is_file()
        assert hook_path.stat().st_mode & 0o111, f"{hook_path.name} must be executable"
        htree = ast.parse(hook_path.read_text(encoding="utf-8"), filename=str(hook_path))
        h_imports: set[str] = set()
        for node in ast.walk(htree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    h_imports.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                h_imports.add(node.module.split(".")[0])
        hook_banned = {"yaml", "urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp", "subprocess"}
        assert not (h_imports & hook_banned), f"Banned imports in {hook_path.name}: {h_imports & hook_banned}"

    hooks_cfg = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    assert "cns-ambient-edit-guard" in hooks_cfg
    pre_tool = hooks_cfg["cns-ambient-edit-guard"]["PreToolUse"]
    assert isinstance(pre_tool, list) and len(pre_tool) == 1
    for tool_tok in ("edit_file", "write_file", "write_to_file", "create_file", "Edit", "Write", "CreateFile"):
        assert tool_tok in pre_tool[0]["matcher"]
    assert pre_tool[0]["hooks"][0]["command"] == "python3 ./hooks/cns_edit_guard.py"


# ---------------------------------------------------------------------------
# 2. Exhaustive truth table for evaluate_ambient_conflict_gate()
# ---------------------------------------------------------------------------


def test_evaluate_ambient_conflict_gate_exhaustive_matrix() -> None:
    rows = list(
        itertools.product(
            (False, True),  # has_live_peer_overlap
            (False, True),  # same_session
            cns_ambient.AMBIENT_CONFLICT_STATES,
            (False, True),  # is_spokesperson
            (False, True),  # has_user_answer
            (False, True),  # force_override
        )
    )
    assert len(rows) == 128

    for overlap, same_sess, state, is_spokes, has_ans, force in rows:
        allowed, action, reason = cns_ambient.evaluate_ambient_conflict_gate(
            overlap, same_sess, state, is_spokes, has_ans, force
        )
        assert isinstance(allowed, bool)
        assert action in cns_ambient.AMBIENT_ACTIONS
        assert isinstance(reason, str) and reason

        if not overlap or same_sess:
            assert allowed is True
            assert action == "allow"
        elif state == "resolved" or has_ans:
            assert allowed is True
            assert action == "resume_with_decision"
        elif force:
            assert allowed is True
            assert action == "allow"
        elif state == "escalated":
            assert allowed is False
            if is_spokes:
                assert action == "ask_user"
            else:
                assert action == "hold_wait_user"
        else:
            assert state in ("none", "negotiating")
            assert allowed is False
            assert action == "negotiate"

    with pytest.raises(ValueError, match="Invalid conflict_state"):
        cns_ambient.evaluate_ambient_conflict_gate(True, False, "bogus", False, False)


# ---------------------------------------------------------------------------
# 3. Solo zero-noise, peer discovery, TTL expiry, privacy, & dual-read
# ---------------------------------------------------------------------------


def test_solo_zero_noise_and_peer_discovery_and_ttl_expiry(tmp_path: Path) -> None:
    repo = _make_cns_repo(tmp_path, "solo_repo")
    base_ts = 1_797_260_000.0

    # Solo status has empty radar and solo=True.
    hb1 = cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-ag-1",
        agent="antigravity-1",
        tool="antigravity",
        paths=["src/auth/login.py"],
        ttl_seconds=900,
        now_ts=base_ts,
    )
    assert hb1["ok"] is True
    assert hb1["peers"] == []
    assert hb1["active_peer_count"] == 0

    st1 = cns_ambient.get_ambient_status(repo, session_id="sess-ag-1", now_ts=base_ts)
    assert st1["solo"] is True
    assert st1["radar"] == ""

    # Second peer joins -> both discover each other with compact bounded radar.
    hb2 = cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-claude-2",
        agent="claude-2",
        tool="claude",
        paths=["docs/readme.md"],
        ttl_seconds=900,
        now_ts=base_ts + 5.0,
    )
    assert hb2["active_peer_count"] == 1
    assert hb2["peers"][0]["session_id"] == "sess-ag-1"

    st2 = cns_ambient.get_ambient_status(repo, session_id="sess-ag-1", now_ts=base_ts + 6.0)
    assert st2["solo"] is False
    assert "claude-2(claude)" in st2["radar"]
    assert len(st2["radar"]) <= cns_ambient.MAX_RADAR_CHARS

    # Advance time past TTL -> sess-ag-1 and sess-claude-2 expire cleanly.
    st_expired = cns_ambient.get_ambient_status(repo, session_id="sess-ag-1", now_ts=base_ts + 1000.0)
    assert st_expired["sessions"] == []
    assert st_expired["solo"] is True


def test_exclude_private_filtering_and_legacy_eos_board_dual_read(tmp_path: Path) -> None:
    repo = _make_cns_repo(tmp_path, "priv_repo", legacy_board=True)
    t0 = 1_797_261_000.0

    cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-a",
        agent="codex-a",
        tool="codex",
        paths=[".cns-local/private/secret_plan.md", "src/auth/login.py"],
        now_ts=t0,
    )
    cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-b",
        agent="cursor-b",
        tool="cursor",
        paths=["internal/private/strategy.md"],
        now_ts=t0 + 1.0,
    )
    # Verify stored under .eos-board/ambient.json via legacy dual-read.
    assert (repo / ".eos-board" / "ambient.json").is_file()

    vis_all = cns_ambient.get_ambient_status(repo, session_id="sess-a", exclude_private=False, now_ts=t0 + 2.0)
    assert any("internal/private/strategy.md" in s["paths"] for s in vis_all["sessions"])

    redacted = cns_ambient.get_ambient_status(repo, session_id="sess-a", exclude_private=True, now_ts=t0 + 2.0)
    for sess in redacted["sessions"]:
        assert not any("private" in p for p in sess["paths"])
    assert "strategy.md" not in redacted["radar"]
    assert "secret_plan.md" not in redacted["radar"]
    assert "[private]" in redacted["radar"]


# ---------------------------------------------------------------------------
# 4. Overlap detection (exact, directory, glob) & self-resolved negotiation
# ---------------------------------------------------------------------------


def test_overlap_detection_exact_directory_glob_and_self_negotiation(tmp_path: Path) -> None:
    repo = _make_cns_repo(tmp_path, "overlap_repo")
    t0 = 1_797_262_000.0

    # Peer A acquires lease on src/auth/login.py.
    l_a = cns_ambient.acquire_ambient_lease(
        repo,
        session_id="sess-a",
        agent="antigravity-a",
        paths=["src/auth/login.py"],
        now_ts=t0,
    )
    assert l_a["ok"] is True
    assert l_a["action"] == "allow"

    # Disjoint path succeeds cleanly.
    l_b_disjoint = cns_ambient.acquire_ambient_lease(
        repo,
        session_id="sess-b",
        agent="claude-b",
        paths=["docs/readme.md"],
        now_ts=t0 + 1.0,
    )
    assert l_b_disjoint["ok"] is True
    assert l_b_disjoint["action"] == "allow"

    # Exact, directory, and glob overlaps all trigger negotiate.
    for cand_path in ("src/auth/login.py", "src/auth", "src/auth/*.py"):
        res = cns_ambient.acquire_ambient_lease(
            repo,
            session_id="sess-c",
            agent="codex-c",
            paths=[cand_path],
            now_ts=t0 + 2.0,
        )
        assert res["ok"] is False
        assert res["action"] == "negotiate"
        assert res["conflict_id"] == "CONFLICT-01"

    # Self-resolution when incompatible -> stays negotiating.
    n1 = cns_ambient.negotiate_ambient_conflict(
        repo,
        conflict_id="CONFLICT-01",
        session_id="sess-a",
        agent="antigravity-a",
        proposal="I will edit src/auth/login.py; please take src/auth/session.py",
        compatible=True,
        resolved_paths=["src/auth/login.py"],
        now_ts=t0 + 3.0,
    )
    assert n1["resolved"] is False
    assert n1["status"] == "negotiating"

    # Peer C initially disagrees (compatible=False) -> stays negotiating.
    n2_no = cns_ambient.negotiate_ambient_conflict(
        repo,
        conflict_id="CONFLICT-01",
        session_id="sess-c",
        agent="codex-c",
        proposal="Need login.py too",
        compatible=False,
        resolved_paths=["src/auth/login.py"],
        now_ts=t0 + 4.0,
    )
    assert n2_no["resolved"] is False

    # Peer C agrees to split to src/auth/session.py -> resolves cleanly without asking user!
    n2_yes = cns_ambient.negotiate_ambient_conflict(
        repo,
        conflict_id="CONFLICT-01",
        session_id="sess-c",
        agent="codex-c",
        proposal="Agreed, taking src/auth/session.py",
        compatible=True,
        resolved_paths=["src/auth/session.py"],
        now_ts=t0 + 5.0,
    )
    assert n2_yes["resolved"] is True
    assert n2_yes["status"] == "resolved"

    msgs = cns_board.read_messages(repo, limit=20)
    assert [m for m in msgs if m.get("kind") == "ambient_negotiate"]

    # Now sess-c can acquire src/auth/session.py cleanly!
    l_c_ok = cns_ambient.acquire_ambient_lease(
        repo,
        session_id="sess-c",
        agent="codex-c",
        paths=["src/auth/session.py"],
        now_ts=t0 + 6.0,
    )
    assert l_c_ok["ok"] is True


# ---------------------------------------------------------------------------
# 5. Concurrent spokesperson election race & Answer-Anywhere unblock
# ---------------------------------------------------------------------------


def test_concurrent_spokesperson_election_exact_one_and_answer_anywhere(tmp_path: Path) -> None:
    repo = _make_cns_repo(tmp_path, "race_repo")
    t0 = 1_797_263_000.0

    # Register 3 sessions with deterministic creation order: sess-1 < sess-2 < sess-3.
    cns_ambient.heartbeat_ambient_session(
        repo, session_id="sess-1", agent="antigravity-1", tool="antigravity", paths=["src/auth/login.py"], now_ts=t0
    )
    cns_ambient.heartbeat_ambient_session(
        repo, session_id="sess-2", agent="claude-2", tool="claude", paths=["src/auth/login.py"], now_ts=t0 + 1.0
    )
    l3 = cns_ambient.acquire_ambient_lease(
        repo, session_id="sess-3", agent="codex-3", paths=["src/auth/login.py"], now_ts=t0 + 2.0
    )
    assert l3["ok"] is False
    cid = l3["conflict_id"]
    assert cid == "CONFLICT-01"

    # Concurrent race: all 3 sessions escalate simultaneously across threads.
    def _escalate(sid: str, agent: str) -> dict:
        return cns_ambient.escalate_ambient_conflict(
            repo,
            conflict_id=cid,
            session_id=sid,
            agent=agent,
            question="Should sess-1 or sess-2 rewrite login.py?",
            options=["sess-1 first", "sess-2 first"],
            reason="Incompatible edits on login.py",
            now_ts=t0 + 5.0,
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [
            pool.submit(_escalate, "sess-3", "codex-3"),
            pool.submit(_escalate, "sess-2", "claude-2"),
            pool.submit(_escalate, "sess-1", "antigravity-1"),
        ]
        results = [f.result() for f in futs]

    spokespersons = {r["spokesperson_session_id"] for r in results}
    assert spokespersons == {"sess-1"}
    assert sum(1 for r in results if r["is_spokesperson"]) == 1
    assert sum(1 for r in results if r["action"] == "ask_user") == 1
    assert sum(1 for r in results if r["action"] == "hold_wait_user") == 2

    for r in results:
        if r["is_spokesperson"]:
            assert "SPOKESPERSON" in r["message"]
        else:
            assert "HOLD" in r["message"]
            assert "duplicate" in r["message"].lower()

    # Only ONE ambient_conflict_escalated message was posted to the board.
    msgs = cns_board.read_messages(repo, limit=50)
    esc_msgs = [m for m in msgs if m.get("kind") == "ambient_conflict_escalated"]
    assert len(esc_msgs) == 1

    # While escalated, acquiring a lease fails with ask_user / hold_wait_user.
    hold_res = cns_ambient.acquire_ambient_lease(
        repo, session_id="sess-2", agent="claude-2", paths=["src/auth/login.py"], now_ts=t0 + 10.0
    )
    assert hold_res["ok"] is False
    assert hold_res["action"] == "hold_wait_user"

    # Answer-anywhere: user answers in sess-3 (NOT the spokesperson chat!).
    resolved = cns_ambient.resolve_ambient_conflict(
        repo,
        conflict_id=cid,
        answer="sess-1 edits login.py first, then sess-2 & sess-3 rebase.",
        answered_by="owner",
        answered_in_session="sess-3",
        create_decision=True,
        now_ts=t0 + 15.0,
    )
    assert resolved["ok"] is True
    assert resolved["status"] == "resolved"
    assert resolved["decision_id"] == "DEC-AMB-01"

    dec = cns_mandates.get_decision(repo, "DEC-AMB-01")
    assert dec is not None and dec["status"] == "resolved"

    msgs_after = cns_board.read_messages(repo, limit=50)
    res_msgs = [m for m in msgs_after if m.get("kind") == "ambient_conflict_resolved"]
    assert len(res_msgs) == 1
    assert res_msgs[0]["priority"] == "high"
    assert res_msgs[0]["to"] == "@all"

    # All peers unblock with resume_with_decision.
    unblocked = cns_ambient.acquire_ambient_lease(
        repo, session_id="sess-2", agent="claude-2", paths=["src/auth/login.py"], now_ts=t0 + 20.0
    )
    assert unblocked["ok"] is True
    assert unblocked["action"] == "resume_with_decision"


# ---------------------------------------------------------------------------
# 6. Subprocess tests for cns_board_poll.py and cns_edit_guard.py
# ---------------------------------------------------------------------------


def test_hooks_subprocess_end_to_end(tmp_path: Path) -> None:
    plugin_data = tmp_path / "plugin_data"
    env = {"PLUGIN_DATA": str(plugin_data)}

    # 1. Non-CNS directory fails open cleanly for both hooks.
    non_cns = tmp_path / "plain_dir"
    non_cns.mkdir(parents=True, exist_ok=True)
    plain_file = non_cns / "hello.py"
    plain_file.write_text("x = 1\n", encoding="utf-8")

    assert _run_hook_subprocess(BOARD_POLL_PY, {"cwd": str(non_cns), "conversation_id": "c0"}, cwd=non_cns, env=env) == {}
    assert (
        _run_hook_subprocess(
            EDIT_GUARD_PY,
            {"cwd": str(non_cns), "conversation_id": "c0", "toolCall": {"name": "edit_file", "args": {"Path": str(plain_file)}}},
            cwd=non_cns,
            env=env,
        )
        == {"decision": "allow"}
    )

    # 2. Solo CNS repo -> cns_board_poll returns {} (zero noise!), cns_edit_guard records lease.
    repo = _make_cns_repo(tmp_path, "hooks_repo")
    target = repo / "src" / "auth" / "login.py"

    poll_solo = _run_hook_subprocess(
        BOARD_POLL_PY,
        {"cwd": str(repo), "conversation_id": "conv-alpha", "agent": "ag-alpha"},
        cwd=repo,
        env=env,
    )
    assert poll_solo == {}

    guard_clean = _run_hook_subprocess(
        EDIT_GUARD_PY,
        {
            "cwd": str(repo),
            "conversation_id": "conv-alpha",
            "agent": "ag-alpha",
            "toolCall": {"id": "t1", "name": "edit_file", "args": {"Path": str(target)}},
        },
        cwd=repo,
        env=env,
    )
    assert guard_clean == {"decision": "allow"}

    # 3. Second session conv-beta polls -> receives compact Ambient Peer Radar!
    poll_beta = _run_hook_subprocess(
        BOARD_POLL_PY,
        {"cwd": str(repo), "conversation_id": "conv-beta", "agent": "claude-beta", "tool": "claude"},
        cwd=repo,
        env=env,
    )
    sys_msgs = [
        str((st.get("systemMessage") or {}).get("systemMessage") or "")
        for st in (poll_beta.get("injectSteps") or [])
    ]
    joined_beta = "\n".join(sys_msgs)
    assert "[CNS AMBIENT]" in joined_beta
    assert "ag-alpha" in joined_beta

    # 4. conv-beta attempts to edit same file -> warning + CONFLICT-01 negotiating recorded.
    guard_overlap = _run_hook_subprocess(
        EDIT_GUARD_PY,
        {
            "cwd": str(repo),
            "conversation_id": "conv-beta",
            "agent": "claude-beta",
            "tool_name": "Edit",
            "tool_input": {"file_path": str(target)},
        },
        cwd=repo,
        env=env,
    )
    assert guard_overlap["hookSpecificOutput"]["permissionDecision"] == "allow"
    assert "CONFLICT-01" in guard_overlap["hookSpecificOutput"]["additionalContext"]

    # 5. Escalate CONFLICT-01 -> cns_edit_guard blocks writes (deny) for both Antigravity & Claude Code!
    cns_ambient.escalate_ambient_conflict(
        repo,
        conflict_id="CONFLICT-01",
        session_id="conv-beta",
        agent="claude-beta",
        question="Who edits login.py?",
    )

    guard_deny_beta = _run_hook_subprocess(
        EDIT_GUARD_PY,
        {
            "cwd": str(repo),
            "conversation_id": "conv-beta",
            "agent": "claude-beta",
            "toolCall": {"id": "t2", "name": "write_file", "args": {"Path": str(target)}},
        },
        cwd=repo,
        env=env,
    )
    assert guard_deny_beta["decision"] == "deny"
    assert "HOLD" in guard_deny_beta["reason"]

    guard_deny_alpha = _run_hook_subprocess(
        EDIT_GUARD_PY,
        {
            "cwd": str(repo),
            "conversation_id": "conv-alpha",
            "agent": "ag-alpha",
            "tool_name": "Write",
            "tool_input": {"file_path": str(target)},
        },
        cwd=repo,
        env=env,
    )
    assert guard_deny_alpha["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "spokesperson" in guard_deny_alpha["hookSpecificOutput"]["permissionDecisionReason"].lower()

    # 6. Answer anywhere -> cns_board_poll delivers RESOLVED broadcast & cns_edit_guard allows!
    cns_ambient.resolve_ambient_conflict(
        repo,
        conflict_id="CONFLICT-01",
        answer="Alpha edits login.py now",
        answered_by="owner",
        answered_in_session="dashboard",
    )

    poll_beta_after = _run_hook_subprocess(
        BOARD_POLL_PY,
        {"cwd": str(repo), "conversation_id": "conv-beta", "agent": "claude-beta", "tool": "claude"},
        cwd=repo,
        env=env,
    )
    joined_after = "\n".join(
        str((st.get("systemMessage") or {}).get("systemMessage") or "")
        for st in (poll_beta_after.get("injectSteps") or [])
    )
    assert "CONFLICT-01 RESOLVED" in joined_after
    assert "Alpha edits login.py now" in joined_after

    guard_allow_after = _run_hook_subprocess(
        EDIT_GUARD_PY,
        {
            "cwd": str(repo),
            "conversation_id": "conv-beta",
            "agent": "claude-beta",
            "toolCall": {"id": "t3", "name": "edit_file", "args": {"Path": str(target)}},
        },
        cwd=repo,
        env=env,
    )
    assert guard_allow_after == {"decision": "allow"}


# ---------------------------------------------------------------------------
# 7. TLA+ model structure & TLC verification (when Java + tla2tools.jar exist)
# ---------------------------------------------------------------------------


def test_tla_ambient_conflict_arbiter_structure_and_tlc(tmp_path: Path) -> None:
    tla_path = TLA_DIR / "CnsAmbientConflictArbiter.tla"
    fixed_cfg = TLA_DIR / "CnsAmbientConflictArbiter.cfg"
    buggy_cfg = TLA_DIR / "CnsAmbientConflictArbiter_Buggy.cfg"
    assert tla_path.is_file()
    assert fixed_cfg.is_file()
    assert buggy_cfg.is_file()

    tla_text = tla_path.read_text(encoding="utf-8")
    assert "---- MODULE CnsAmbientConflictArbiter ----" in tla_text
    assert "\n====" in tla_text
    assert "Models: framework/cns_ambient.py" in tla_text
    for inv in (
        "InvAtMostOneSpokesperson",
        "InvNoConcurrentConflictingWrite",
        "InvHoldingPeersUnblockOnAnswer",
    ):
        assert re.search(rf"(?m)^{inv}\s*==", tla_text), f"Missing invariant {inv}"
        assert inv in fixed_cfg.read_text(encoding="utf-8")
        assert inv in buggy_cfg.read_text(encoding="utf-8")

    java_bin = run_tlc.find_java()
    jar_path = run_tlc.find_tla2tools_jar()
    if java_bin is None or jar_path is None:
        pytest.skip("java or tla2tools.jar not installed in environment")

    work = tmp_path / "tlc_work"
    work.mkdir(parents=True, exist_ok=True)
    shutil.copy2(tla_path, work / tla_path.name)
    shutil.copy2(fixed_cfg, work / fixed_cfg.name)
    shutil.copy2(buggy_cfg, work / buggy_cfg.name)

    res_fixed = run_tlc.run_single_config(
        {
            "config": work / fixed_cfg.name,
            "config_rel": "formal/tla/CnsAmbientConflictArbiter.cfg",
            "tla": work / tla_path.name,
            "tla_rel": "formal/tla/CnsAmbientConflictArbiter.tla",
            "module": "CnsAmbientConflictArbiter",
            "expected": "pass",
        },
        java_bin=java_bin,
        jar_path=jar_path,
    )
    assert res_fixed["ok"] is True, res_fixed

    res_buggy = run_tlc.run_single_config(
        {
            "config": work / buggy_cfg.name,
            "config_rel": "formal/tla/CnsAmbientConflictArbiter_Buggy.cfg",
            "tla": work / tla_path.name,
            "tla_rel": "formal/tla/CnsAmbientConflictArbiter.tla",
            "module": "CnsAmbientConflictArbiter",
            "expected": "fail",
        },
        java_bin=java_bin,
        jar_path=jar_path,
    )
    assert res_buggy["ok"] is True, res_buggy
    assert res_buggy["violated_invariant"] == "InvAtMostOneSpokesperson"


def test_dashboard_ambient_conflict_panel_node_dom_i18n_and_http(tmp_path: Path) -> None:
    """Verify 14-locale ambient UI keys, RTL-safe CSS, cns_site HTTP endpoints, and Node DOM render/resolve."""
    if str(FRAMEWORK) not in sys.path:
        sys.path.insert(0, str(FRAMEWORK))
    import http.client
    import io
    import cns_site
    import epic as epic_mod

    i18n_dir = FRAMEWORK / "site_assets" / "i18n"
    locales_meta = json.loads((i18n_dir / "locales.json").read_text(encoding="utf-8"))
    assert len(locales_meta) == 14
    ambient_keys = [
        "board.ambient_conflicts_heading",
        "board.ambient_conflicts_count",
        "board.ambient_spokesperson",
        "board.ambient_default_question",
        "board.ambient_answer_placeholder",
        "board.ambient_answer_aria",
        "board.ambient_answer_btn",
        "board.ambient_resolving_btn",
        "board.ambient_readonly_hint",
        "board.ambient_resolved_toast",
        "board.ambient_resolve_failed",
    ]
    for loc in locales_meta:
        cat = json.loads((i18n_dir / f"{loc['code']}.json").read_text(encoding="utf-8"))
        for k in ambient_keys:
            assert k in cat and isinstance(cat[k], str) and cat[k].strip(), f"{loc['code']}.json missing {k}"

    css_text = (FRAMEWORK / "site_assets" / "styles.css").read_text(encoding="utf-8")
    assert ".ambient-conflict-item" in css_text
    assert "border-inline-start: 3.5px solid var(--danger);" in css_text

    # Verify live HTTP handler contract for GET /api/ambient/status and POST /api/ambient/resolve
    repo = _make_cns_repo(tmp_path, "site_ambient_repo")
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True, capture_output=True)

    cns_ambient.heartbeat_ambient_session(repo, session_id="chat-a", agent="agent-a", paths=["src/auth/login.py"])
    cns_ambient.heartbeat_ambient_session(repo, session_id="chat-b", agent="agent-b", paths=["src/auth/login.py"])
    cns_ambient.acquire_ambient_lease(repo, session_id="chat-a", agent="agent-a", paths=["src/auth/login.py"])
    lease_b = cns_ambient.acquire_ambient_lease(repo, session_id="chat-b", agent="agent-b", paths=["src/auth/login.py"])
    cid = lease_b["conflict_id"]
    cns_ambient.escalate_ambient_conflict(
        repo,
        conflict_id=cid,
        session_id="chat-a",
        agent="agent-a",
        question="Keep session token TTL at 15m or 60m?",
        options=["15m", "60m"],
    )

    def _dispatch(
        server: object,
        method: str,
        path: str,
        *,
        body_json: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, object]:
        port = server.server_address[1]
        req_hdrs = {"Host": f"127.0.0.1:{port}"}
        body_bytes = b""
        if body_json is not None:
            body_bytes = json.dumps(body_json).encode("utf-8")
            req_hdrs["Content-Type"] = "application/json"
            req_hdrs["Content-Length"] = str(len(body_bytes))
        if headers:
            req_hdrs.update(headers)

        class _FakeSocket:
            def __init__(self, req_bytes: bytes) -> None:
                self._in = io.BytesIO(req_bytes)
                self._out = io.BytesIO()

            def makefile(self, mode: str, *args: object, **kwargs: object):
                return self._in if "r" in mode else self._out

            def sendall(self, data: bytes) -> None:
                self._out.write(data)

            def close(self) -> None:
                return None

        req_lines = [f"{method} {path} HTTP/1.1"]
        for k, v in req_hdrs.items():
            req_lines.append(f"{k}: {v}")
        req_lines.append("")
        req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + body_bytes
        fake_sock = _FakeSocket(req_bytes)
        server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
        resp_raw = fake_sock._out.getvalue()

        class _FakeRespSock:
            def __init__(self, data: bytes) -> None:
                self._bio = io.BytesIO(data)

            def makefile(self, mode: str, *args: object, **kwargs: object):
                return self._bio

        resp = http.client.HTTPResponse(_FakeRespSock(resp_raw))  # type: ignore[arg-type]
        resp.begin()
        resp_body = resp.read()
        ctype = resp.getheader("Content-Type") or ""
        if "application/json" in ctype:
            return resp.status, json.loads(resp_body.decode("utf-8"))
        return resp.status, resp_body.decode("utf-8", errors="replace")

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=False, epic_mod=epic_mod)
    try:
        st_html, html_body = _dispatch(srv, "GET", "/")
        assert st_html == 200 and isinstance(html_body, str)
        m_rt = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_body, re.DOTALL)
        assert m_rt, "Missing window.__EOS_RUNTIME__ in index HTML"
        rt_cfg = json.loads(m_rt.group(1))
        assert rt_cfg["ambient_status_api"] == "/api/ambient/status"
        assert rt_cfg["ambient_resolve_api"] == "/api/ambient/resolve"
        csrf = rt_cfg["csrf_token"]

        st_status, body_status = _dispatch(srv, "GET", "/api/ambient/status")
        assert st_status == 200 and isinstance(body_status, dict)
        assert len(body_status["escalated_conflicts"]) == 1
        assert body_status["escalated_conflicts"][0]["conflict_id"] == cid

        st_no_csrf, _ = _dispatch(
            srv,
            "POST",
            "/api/ambient/resolve",
            body_json={"conflict_id": cid, "answer": "Use 15m"},
        )
        assert st_no_csrf == 403

        st_res, body_res = _dispatch(
            srv,
            "POST",
            "/api/ambient/resolve",
            body_json={"conflict_id": cid, "answer": "Use 15m"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_res == 200 and isinstance(body_res, dict)
        assert body_res["ok"] is True
        assert body_res["conflict_id"] == cid
        assert body_res["status"] == "resolved"

        st_after, body_after = _dispatch(srv, "GET", "/api/ambient/status")
        assert st_after == 200 and isinstance(body_after, dict)
        assert body_after["escalated_conflicts"] == []
    finally:
        srv.server_close()

    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node not installed")

    node_script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}
const byId = new Map();
const makeEl = (tag, props = {}) => {
  let htmlBuf = "";
  const el = {
    tagName: String(tag).toUpperCase(),
    id: props.id || "",
    className: props.className || "",
    hidden: Boolean(props.hidden),
    value: "",
    textContent: "",
    children: [],
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    classList: {
      add() {}, remove() {}, toggle() {}, contains: () => false,
    },
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) { htmlBuf = String(val == null ? "" : val); },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild() {},
    insertBefore(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    insertAdjacentElement(_pos, c) { if (c && c.id) byId.set(c.id, c); return c; },
    remove() {},
    focus() {},
    scrollIntoView() {},
    showModal() {},
    close() {},
    closest() { return null; },
    addEventListener() {},
    querySelector(sel) {
      if (typeof sel === "string" && sel.startsWith("#")) return byId.get(sel.slice(1)) || null;
      if (sel === ".toast-close-btn") return makeEl("button");
      return null;
    },
    querySelectorAll() { return []; },
  };
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
};

const body = makeEl("body");
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
}
tabsBar.appendChild(navTabs);
body.appendChild(tabsBar);
const mainEl = makeEl("main", { className: "main" });
for (const p of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "board"]) {
  mainEl.appendChild(makeEl("section", { id: `panel-${p}`, className: "tab-panel" }));
}
body.appendChild(mainEl);
for (const id of [
  "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
  "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "chatFabWrap", "chatFabBtn", "chatFabHideBtn", "inspectorDialog", "inspectorTitle", "inspectorBadges",
  "inspectorBody", "cmdPalette", "cmdPaletteInput", "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap",
  "exportMenuBtn", "exportDropdown", "toastStack", "topInboxBtn", "topInboxUnreadBadge",
  "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn", "portfolioCountBadge",
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner"
]) {
  body.appendChild(makeEl("div", { id }));
}

const fetchCalls = [];
let statusPayload = {
  ok: true,
  escalated_conflicts: [
    {
      conflict_id: "CONFLICT-01",
      spokesperson_agent: "agent-a",
      question: "Use Redis or SQLite cache <img src=x onerror=alert(1)>?",
      options: ["Redis", "SQLite"],
      paths: ["framework/cns_ambient.py"]
    }
  ]
};

const baseSnap = {
  meta: { repo_id: "r1", repo_name: "Repo 1", enabled_modules: [], counts: {} },
  streams: [],
  epics: [],
  items: [],
  board: {
    has_board_activity: true,
    messages: [
      { id: "msg-1", ts: "2026-12-14T15:00:00Z", from_agent: "agent-a", kind: "ambient_escalate", to: "@owner", message: "Need conflict decision" }
    ],
  },
};

const sandbox = {
  window: {
    location: { hash: "#board", search: "", pathname: "/", href: "http://127.0.0.1:8765/#board" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: baseSnap,
    __EOS_RUNTIME__: {
      live_api: "/api/snapshot.json",
      writable: true,
      csrf_token: "csrf-v223",
      ambient_status_api: "/api/ambient/status",
      ambient_resolve_api: "/api/ambient/resolve",
    },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: bundles.en,
    __EOS_I18N_BUNDLES__: bundles,
    addEventListener() {},
  },
  document: {
    body,
    documentElement: makeEl("html", { lang: "en-US", dir: "ltr" }),
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === ".tabs" ? navTabs : sel === "main.main" ? mainEl : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  fetch: async (url, opts = {}) => {
    fetchCalls.push({ url, opts });
    const hdrs = { get: () => "application/json" };
    if (String(url).includes("/api/snapshot.json")) {
      return { ok: true, status: 200, headers: hdrs, json: async () => baseSnap };
    }
    if (String(url).includes("/api/ambient/resolve")) {
      statusPayload = { ok: true, escalated_conflicts: [] };
      return { ok: true, status: 200, headers: hdrs, json: async () => ({ ok: true }) };
    }
    return { ok: true, status: 200, headers: hdrs, json: async () => statusPayload };
  },
  navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  history: { replaceState() {} },
  HTMLDialogElement: function() {},
  AbortController,
  ResizeObserver: class { observe() {} disconnect() {} },
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {}, console,
  module: { exports: {} },
};
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

(async () => {
  await new Promise((r) => setTimeout(r, 10));
  await app.fetchAmbientStatus(false);
  app.renderBoard();
  const htmlWithConflict = byId.get("panel-board").innerHTML;
  assert(htmlWithConflict.includes('id="boardAmbientConflictsPanel"'));
  assert(htmlWithConflict.includes("CONFLICT-01"));
  assert(htmlWithConflict.includes("Ambient Peer Conflicts"));
  assert(!htmlWithConflict.includes("<img src=x"), "HTML in conflict question must be escaped");
  assert(htmlWithConflict.includes('data-ambient-option-value="Redis"'));

  await app.submitAmbientConflictResolve("CONFLICT-01", "Redis");
  const resolveCall = fetchCalls.find((c) => String(c.url).includes("/api/ambient/resolve"));
  assert(resolveCall, "Expected POST /api/ambient/resolve");
  assert.strictEqual(resolveCall.opts.method, "POST");
  assert.strictEqual(resolveCall.opts.headers["X-SwarmCNS-CSRF"], "csrf-v223");
  assert.strictEqual(JSON.parse(resolveCall.opts.body).answer, "Redis");

  const htmlAfterResolve = byId.get("panel-board").innerHTML;
  assert(!htmlAfterResolve.includes("boardAmbientConflictsPanel"), "Panel must stay hidden when 0 conflicts remain");
  console.log("AMBIENT_UI_DOM_OK");
})().catch((err) => { console.error(err); process.exit(1); });
'''
    proc = subprocess.run([node_bin, "-e", node_script], cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    assert "AMBIENT_UI_DOM_OK" in proc.stdout
