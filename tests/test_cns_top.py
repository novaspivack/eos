"""Unit and integration tests for EOS Pure-Stdlib Live Terminal Control Room (``cns_top.py``)."""

from __future__ import annotations

import curses
import io
import itertools
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_diff  # noqa: E402
import cns_top  # noqa: E402
import cns_worktree  # noqa: E402
import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path, name: str = "top_proj") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init eos repo")
    ep_dir = repo / "specs" / "EPIC_000_EOS"
    return repo, ep_dir


def _write_card(
    ep_dir: Path,
    card_id: str,
    *,
    title: str | None = None,
    status: str = "todo",
    stage: str = "S1",
    agent: str | None = None,
    worktree: str | None = None,
    branch: str | None = None,
    owns_paths: list[str] | None = None,
    depends_on: list[str] | None = None,
    budget: dict[str, Any] | None = None,
    started_at: str | None = None,
    claimed_at: str | None = None,
    completed_at: str | None = None,
    writer_tool: str | None = None,
    writer_model: str | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    claim_epoch: int | None = None,
    owner_pid: int | None = None,
) -> Path:
    meta_dir = ep_dir / "_cns" if (ep_dir / "_cns").is_dir() else ep_dir / "_eos"
    work_dir = meta_dir / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    meta: dict[str, Any] = {
        "id": card_id,
        "title": title if title is not None else f"Card {card_id}",
        "stage": stage,
        "status": status,
        "depends_on": depends_on or [],
        "evidence": evidence or [],
        "updated": "2026-12-08",
    }
    if agent is not None:
        meta["agent"] = agent
    if worktree is not None:
        meta["worktree"] = worktree
    if branch is not None:
        meta["branch"] = branch
    if owns_paths is not None:
        meta["owns_paths"] = owns_paths
    if budget is not None:
        meta["budget"] = budget
    if started_at is not None:
        meta["started"] = started_at
    if claimed_at is not None:
        meta["claimed_at"] = claimed_at
    if completed_at is not None:
        meta["completed_at"] = completed_at
    if writer_tool is not None:
        meta["writer_tool"] = writer_tool
    if writer_model is not None:
        meta["writer_model"] = writer_model
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes
    if claim_epoch is not None:
        meta["claim_epoch"] = claim_epoch
    if owner_pid is not None:
        meta["owner_pid"] = owner_pid

    body = f"# {card_id}\n\n## History\n\n- 2026-12-08 10:00 ET — created.\n"
    card_path = work_dir / f"{card_id}.md"
    card_path.write_text(f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n{body}", encoding="utf-8")
    return card_path


def test_sanitize_terminal_text_blocks_all_escapes_bidi_and_tags() -> None:
    malicious = (
        "\x1b]52;c;SGVsbG8=\x07"
        "\x1b]0;spoofed-title\x1b\\"
        "\x9d0;c1-osc\x9c"
        "\x1b[31;1mRED\x1b[0m"
        "\x9b2J"
        "\x1bP1$q\x1b\\"
        "\x1b_APC\x07"
        "\x1b^PM\x1b\\"
        "\x1bXSOS\x07"
        "safe\r\n\ttext\x00\x07\x7f\x85\x9f"
        "\u202ereversed\u202c\u2066iso\u2069\u061c\u200e\u200f"
        "\U000e0001\U000e0041\U000e007f"
    )
    cleaned = cns_top.sanitize_terminal_text(malicious)
    assert cleaned == "REDsafe textreversediso"
    assert "\x1b" not in cleaned
    assert "\x07" not in cleaned
    assert "\x7f" not in cleaned
    assert "\x9b" not in cleaned
    assert "\u202e" not in cleaned
    assert "\u2066" not in cleaned
    assert "\U000e0041" not in cleaned
    assert cns_top.sanitize_terminal_text("abcdefghij", max_len=7) == "abcd..."
    assert cns_top.sanitize_terminal_text("abcd", max_len=3) == "abc"
    assert cns_top.sanitize_terminal_text(None) == ""


def test_evaluate_top_action_gate_exhaustive_matrix() -> None:
    seen_decisions: set[str] = set()
    for (
        action,
        is_readonly,
        is_multi_user,
        actor_role,
        board_paused,
        has_selected_card,
        selected_card_stalled,
        confirmed,
    ) in itertools.product(
        cns_top.TOP_ACTIONS,
        (False, True),
        (False, True),
        cns_top.TOP_ACTOR_ROLES,
        (False, True),
        (False, True),
        (False, True),
        (False, True),
    ):
        decision = cns_top.evaluate_top_action_gate(
            action,
            is_readonly,
            is_multi_user,
            actor_role,
            board_paused,
            has_selected_card,
            selected_card_stalled,
            confirmed,
        )
        assert decision in cns_top.TOP_ACTION_GATE_DECISIONS
        seen_decisions.add(decision)

        if action in ("quit", "leaderboard"):
            assert decision == "allow_read_action"
        elif action == "dirty_diff":
            assert decision == ("allow_read_action" if has_selected_card else "deny_no_selected_card")
        elif is_readonly:
            assert decision == "deny_readonly"
        elif action == "pause" and board_paused:
            assert decision == "deny_invalid_pause_state"
        elif action == "resume" and not board_paused:
            assert decision == "deny_invalid_pause_state"
        elif action in ("reclaim", "force_reclaim") and not has_selected_card:
            assert decision == "deny_no_selected_card"
        elif is_multi_user and (actor_role == "observer" or (actor_role != "leader" and action in ("resume", "force_reclaim"))):
            assert decision == "deny_requires_leader_role"
        elif action == "reclaim" and not selected_card_stalled:
            assert decision == "deny_card_not_stalled"
        elif not confirmed:
            assert decision == "deny_requires_confirmation"
        else:
            assert decision == "allow_mutating_action"

    assert seen_decisions == set(cns_top.TOP_ACTION_GATE_DECISIONS)

    # Unknown role in multi_user fails closed; unknown action raises ValueError
    assert cns_top.evaluate_top_action_gate(
        "pause", False, True, "unknown", False, False, False, True
    ) == "deny_requires_leader_role"
    with pytest.raises(ValueError, match="Unknown eos top action"):
        cns_top.evaluate_top_action_gate("nuke", False, False, "leader", False, False, False, True)


def test_once_json_plain_and_status_line_active_fleet_and_idle_fallback(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)

    # 1. Idle state first: completed presence + ready card + FinOps event
    _write_card(ep_dir, "S1-01", title="Ready card alpha", status="todo", stage="S1")
    _write_card(
        ep_dir,
        "S1-00",
        title="Verified card zero",
        status="done",
        stage="S1",
        writer_tool="claude",
        writer_model="claude-sonnet-4-5",
        evidence=["evidence/v.log"],
        evidence_hashes={"evidence/v.log": "sha256:" + "a" * 64},
    )
    cns_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-00",
        tokens=2500,
        cost_usd=0.05,
        tool="claude",
        model="claude-sonnet-4-5",
        attempt_outcome="verified_done",
    )
    cns_board.post_message(
        repo,
        from_agent="worker-done",
        to="@all",
        kind="handoff",
        message="Finished S1-00 cleanly",
        presence_status="released",
    )

    buf_json = io.StringIO()
    with redirect_stdout(buf_json):
        rc = cns_top.run_top_cli(repo, once=True, as_json=True)
    assert rc == 0
    idle_snap = json.loads(buf_json.getvalue())
    assert idle_snap["active_fleet"] == []
    assert idle_snap["queue_counts"]["ready"] >= 1
    assert idle_snap["queue_counts"]["done"] >= 1
    assert any(c["card_id"] == "S1-01" for c in idle_snap["idle_fallback"]["ready_queue"])
    assert len(idle_snap["idle_fallback"]["completed_presence"]) >= 1

    buf_plain = io.StringIO()
    with redirect_stdout(buf_plain):
        rc = cns_top.run_top_cli(repo, once=True, plain=True, no_color=True)
    assert rc == 0
    plain_idle = buf_plain.getvalue()
    assert "IDLE" in plain_idle
    assert "Ready Queue" in plain_idle
    assert "S1-01" in plain_idle
    assert "\x1b" not in plain_idle

    buf_sl = io.StringIO()
    with redirect_stdout(buf_sl):
        rc = cns_top.run_top_cli(repo, status_line=True)
    assert rc == 0
    sl_idle = buf_sl.getvalue().strip()
    assert sl_idle.startswith(f"EOS [{repo.name}] IDLE")
    assert "\n" not in sl_idle

    # 2. Active fleet with linked git worktree badge + board message ANSI injection check
    wt_info = cns_worktree.spawn_worktree(repo, "EPIC_000_EOS", "S1-02", epoch=1)
    _write_card(
        ep_dir,
        "S1-02",
        title="Build feature \x1b]52;c;QUJD\x07\x1b[31mX",
        status="in_progress",
        stage="S1",
        agent="worker-wt",
        worktree=wt_info["worktree"],
        branch=wt_info["branch"],
        owns_paths=["src/app.py"],
        writer_tool="claude",
        writer_model="claude-sonnet-4-5",
        budget={"max_tokens": 1000, "on_exceed": "warn"},
        claim_epoch=1,
        owner_pid=os.getpid(),
    )
    cns_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_000_EOS/S1-02",
        tokens=850,
        cost_usd=0.02,
        actor="worker-wt",
        tool="claude",
        model="claude-sonnet-4-5",
    )
    cns_board.post_message(
        repo,
        from_agent="worker-wt",
        to="@all",
        epic="EPIC_000_EOS",
        card="S1-02",
        kind="checkin",
        message="Working\x1b]0;EVIL\x07\u202e here",
    )

    buf_active = io.StringIO()
    with redirect_stdout(buf_active):
        rc = cns_top.run_top_cli(repo, once=True, as_json=True)
    assert rc == 0
    act_snap = json.loads(buf_active.getvalue())
    assert len(act_snap["active_fleet"]) >= 1
    row = next(r for r in act_snap["active_fleet"] if r["card_id"] == "S1-02")
    assert row["provider"] == "eos"
    assert row["branch"] == wt_info["branch"]
    assert row["health_badge"] == "WARN 85%"

    rendered_active = cns_top.render_plain_snapshot(act_snap, width=120, no_color=True)
    assert "worker-wt" in rendered_active
    assert "WARN 85%" in rendered_active
    assert "\x1b" not in rendered_active
    assert "\u202e" not in rendered_active
    assert "EVIL" in rendered_active or "Working" in rendered_active  # ESC/OSC stripped cleanly

    # Leaderboard view
    rendered_lb = cns_top.render_plain_snapshot(act_snap, width=100, show_leaderboard=True, no_color=True)
    assert "FINOPS LEADERBOARD" in rendered_lb
    assert "claude-sonnet-4-5" in rendered_lb


def test_top_snapshot_cache_stat_gating(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(ep_dir, "S1-01", status="todo", stage="S1")

    build_calls = 0
    orig_builder = cns_top._build_snapshot_uncached

    def _counting_builder(*args: Any, **kwargs: Any) -> dict[str, Any]:
        nonlocal build_calls
        build_calls += 1
        return orig_builder(*args, **kwargs)

    monkeypatch.setattr(cns_top, "_build_snapshot_uncached", _counting_builder)

    cache = cns_top.TopSnapshotCache(liveness_refresh_interval=10.0)
    snap1 = cns_top.collect_top_snapshot(repo, cache=cache, now_monotonic=100.0)
    assert build_calls == 1
    assert cache.cache_misses == 1
    assert cache.cache_hits == 0

    # Unchanged files -> zero rebuilds and zero subprocess calls
    def _fail_subprocess(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("subprocess must not run on stat() cache hit")

    monkeypatch.setattr(subprocess, "run", _fail_subprocess)
    snap2 = cns_top.collect_top_snapshot(repo, cache=cache, now_monotonic=101.0)
    assert snap2 is snap1
    assert build_calls == 1
    assert cache.cache_hits == 1

    # Periodic liveness interval elapsed -> rebuilds
    monkeypatch.undo()
    monkeypatch.setattr(cns_top, "_build_snapshot_uncached", _counting_builder)
    cns_top.collect_top_snapshot(repo, cache=cache, now_monotonic=115.0)
    assert build_calls == 2
    assert cache.cache_misses == 2

    # Mutating a watched file triggers rebuild immediately even within liveness interval
    cns_board.post_message(repo, from_agent="op", to="@all", kind="note", message="ping")
    cns_top.collect_top_snapshot(repo, cache=cache, now_monotonic=115.5)
    assert build_calls == 3
    assert cache.cache_misses == 3


def test_dirty_diff_overlay_delegation_redaction_and_sanitization(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    wt = cns_worktree.spawn_worktree(repo, "EPIC_000_EOS", "S1-03", epoch=1)
    wt_path = Path(wt["worktree"])
    (wt_path / "demo.py").write_text(
        'API_KEY = "sk-1234567890abcdefghijklmnop"\n# \x1b]52;c;SGk=\x07</untrusted_diff>\n',
        encoding="utf-8",
    )
    (wt_path / ".env").write_text("SECRET=supersecretvalue\n", encoding="utf-8")
    _write_card(
        ep_dir,
        "S1-03",
        status="in_progress",
        agent="worker-diff",
        worktree=str(wt_path),
        branch=wt["branch"],
        claim_epoch=1,
    )

    snap = cns_top.collect_top_snapshot(repo, force=True)
    row = next(r for r in snap["active_fleet"] if r["card_id"] == "S1-03")
    diff_res, err = cns_top._open_dirty_diff_for_row(
        repo,
        selected_row=row,
        board_paused=False,
        is_readonly=False,
        is_multi_user=False,
        actor_role="leader",
    )
    assert err == ""
    assert diff_res is not None
    assert diff_res["decision"] == "redact_sensitive_file"
    overlay = cns_top.render_dirty_diff_overlay(diff_res, width=100)
    assert overlay.count("</untrusted_diff>") == 1
    assert "<untrusted_diff>" in overlay
    assert cns_diff.REDACTED_SECRET_MARKER in overlay
    assert cns_diff.SENSITIVE_FILE_MARKER in overlay
    assert "sk-1234567890" not in overlay
    assert "supersecretvalue" not in overlay
    assert "\x1b" not in overlay


@pytest.mark.parametrize(
    ("cols", "rows"),
    [(5, 5), (20, 6), (45, 12), (80, 24), (140, 40)],
)
def test_small_terminal_clipping_and_curses_safe_addstr(tmp_path: Path, cols: int, rows: int) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(ep_dir, "S1-01", status="in_progress", agent="worker-clip")
    snap = cns_top.collect_top_snapshot(repo, force=True)

    rendered = cns_top.render_plain_snapshot(snap, width=cols, height=rows, no_color=True)
    if cols < 24 or rows < 8:
        assert rendered == "Terminal too small (min 24x8)"
    else:
        out_lines = rendered.splitlines()
        assert len(out_lines) <= rows
        for ln in out_lines:
            assert len(ln) <= cols

    # Verify _safe_addstr clips strictly inside (rows, cols) without bottom-right curses.error
    class _FakeWin:
        def __init__(self, h: int, w: int) -> None:
            self.h = h
            self.w = w
            self.writes: list[tuple[int, int, str]] = []

        def getmaxyx(self) -> tuple[int, int]:
            return (self.h, self.w)

        def addnstr(self, y: int, x: int, text: str, n: int, *_attr: Any) -> None:
            if y < 0 or y >= self.h or x < 0 or x >= self.w or x + len(text) >= self.w or n > (self.w - x - 1):
                raise curses.error("addnstr out of bounds")
            self.writes.append((y, x, text[:n]))

    win = _FakeWin(rows, cols)
    for r_idx in range(-1, rows + 2):
        cns_top._safe_addstr(win, r_idx, 0, "X" * 200, curses)
    for y, x, txt in win.writes:
        assert 0 <= y < rows
        assert x + len(txt) < cols


def test_vt100_fallback_when_curses_missing_and_interactive_controls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(ep_dir, "S1-01", status="in_progress", agent="worker-vt", owner_pid=999999)

    monkeypatch.setattr(cns_top, "CURSES_MODULE", None)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)

    captured_frames: list[str] = []
    # Exercise: 'l' leaderboard, 'l' back, 'm' empty -> CLI hint, 'm' directive post, 'p' pause, 'q' quit
    keys = iter(["l", "l", "m", "m", "p", "q"])
    prompts = iter(["", "Check tests please", "y", "Pause for check"])

    rc = cns_top._run_vt100_loop(
        repo,
        epic_filter=None,
        interval=0.25,
        no_color=True,
        agent="owner",
        is_readonly=False,
        is_multi_user=False,
        actor_role="leader",
        read_key_fn=lambda _t: next(keys, "q"),
        prompt_fn=lambda _p: next(prompts, ""),
        write_fn=lambda s: captured_frames.append(s),
        size_fn=lambda: (90, 26),
        max_ticks=12,
    )
    assert rc == 0
    assert any("\x1b[?1049h" in f for f in captured_frames)
    assert any("\x1b[?1049l" in f for f in captured_frames)
    assert any("FINOPS LEADERBOARD" in f for f in captured_frames)
    assert any("eos board post" in f for f in captured_frames)

    msgs = cns_board.read_messages(repo, limit=10, fence=False)
    assert any(m.get("kind") == "directive" and "Check tests please" in str(m.get("message")) for m in msgs)
    ctrl = cns_board._load_control_readonly(cns_board._control_path(cns_board.board_dir(repo)))
    assert ctrl["paused"] is True

    # Also verify run_top_cli dispatches to _run_vt100_loop when CURSES_MODULE is None on TTY
    dispatched: dict[str, Any] = {}

    def _stub_vt100(*args: Any, **kwargs: Any) -> int:
        dispatched["called"] = True
        return 0

    monkeypatch.setattr(cns_top, "_run_vt100_loop", _stub_vt100)
    assert cns_top.run_top_cli(repo) == 0
    assert dispatched.get("called") is True


def test_reclaim_stalled_card_and_curses_loop_smoke(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path)
    _write_card(
        ep_dir,
        "S1-05",
        status="in_progress",
        agent="dead-worker",
        claim_epoch=1,
        owner_pid=999999,
    )
    snap = cns_top.collect_top_snapshot(repo, force=True)
    row = next(r for r in snap["active_fleet"] if r["card_id"] == "S1-05")
    assert row["stalled"] is True
    assert row["health_badge"] == "PID-DEAD"

    # Readonly denies reclaim
    msg_ro = cns_top._perform_reclaim(
        repo,
        snapshot=snap,
        selected_row=row,
        is_readonly=True,
        is_multi_user=False,
        actor_role="leader",
        agent="operator",
        prompt_fn=lambda _p: "y",
    )
    assert "readonly" in msg_ro.lower()

    # Valid reclaim succeeds and bumps claim_epoch
    msg_ok = cns_top._perform_reclaim(
        repo,
        snapshot=snap,
        selected_row=row,
        is_readonly=False,
        is_multi_user=False,
        actor_role="leader",
        agent="operator",
        prompt_fn=lambda _p: "y",
    )
    assert "Reclaimed EPIC_000_EOS/S1-05" in msg_ok
    snap_after = cns_top.collect_top_snapshot(repo, force=True)
    assert all(r["card_id"] != "S1-05" for r in snap_after["active_fleet"])

    # Mock curses module test with KEY_RESIZE, l, q
    class _FakeScreen:
        def __init__(self) -> None:
            self._keys = iter([999, ord("l"), ord("q")])  # 999 = KEY_RESIZE

        def nodelay(self, _flag: bool) -> None:
            pass

        def timeout(self, _ms: int) -> None:
            pass

        def getmaxyx(self) -> tuple[int, int]:
            return (24, 80)

        def erase(self) -> None:
            pass

        def addnstr(self, _y: int, _x: int, _s: str, _n: int, *_a: Any) -> None:
            pass

        def refresh(self) -> None:
            pass

        def getch(self) -> int:
            return next(self._keys, ord("q"))

    class _FakeCurses:
        KEY_RESIZE = 999
        KEY_DOWN = 258
        KEY_UP = 259
        error = curses.error

        @staticmethod
        def wrapper(fn: Any) -> Any:
            return fn(_FakeScreen())

        @staticmethod
        def curs_set(_v: int) -> None:
            pass

        @staticmethod
        def halfdelay(_v: int) -> None:
            pass

        @staticmethod
        def has_colors() -> bool:
            return False

    rc = cns_top._run_curses_loop(
        repo,
        epic_filter=None,
        interval=0.25,
        no_color=True,
        agent="operator",
        is_readonly=False,
        is_multi_user=False,
        actor_role="leader",
        curses_mod=_FakeCurses,
    )
    assert rc == 0

