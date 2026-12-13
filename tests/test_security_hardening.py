"""Tests for EPIC_002_SEC Wave 1 core security, lock-safety, anti-DoS, and perf hygiene (S1-01 & S1-02)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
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
import epic as epic_mod  # noqa: E402
import streams as streams_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo_with_epic(tmp_path: Path, name: str = "sec_repo") -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    (repo / "app").mkdir(parents=True)
    (repo / "app" / "core.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Sec Tester")
    _git(repo, "config", "user.email", "sec@example.com")
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "install.py"), "--destination", str(repo)],
        check=True,
        capture_output=True,
        text=True,
    )
    ep_dir = repo / "specs" / "EPIC_001_SEC"
    epic_mod.init_epic(ep_dir, "EPIC_001_SEC", "Security Test Epic", light=False, scope="Test scope")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Task one",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Scope one",
        owns_paths=["app/core.py"],
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Task two",
        "S1",
        None,
        None,
        None,
        None,
        [],
        [],
        [],
        [],
        "Scope two",
        owns_paths=["app/other.py"],
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, ep


@pytest.fixture(autouse=True)
def _reset_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()


# ---------------------------------------------------------------------------
# 1. cns_config: yaml_safe_load & load_local_policy
# ---------------------------------------------------------------------------


def test_yaml_safe_load_and_streams_front_matter(tmp_path: Path) -> None:
    data = cns_config.yaml_safe_load("a: 1\nb: [x, y]\n")
    assert data == {"a": 1, "b": ["x", "y"]}
    assert cns_config.yaml_safe_load("") is None

    fm, body = streams_mod._split_front_matter("---\nid: S1-01\ntags: [sec]\n---\nHello\n")
    assert fm == {"id": "S1-01", "tags": ["sec"]}
    assert "Hello" in body


def test_load_local_policy_merges_repo_over_global_and_validates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".cns").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)

    repo = tmp_path / "repo"
    (repo / ".cns-local").mkdir(parents=True)

    # Defaults when absent
    empty = cns_config.load_local_policy(repo)
    assert empty == {
        "allowed_transports": [],
        "allowed_plugins": [],
        "ignore_remote_pause": False,
    }

    # Global policy merged under repo-local policy
    (fake_home / ".cns" / "local_policy.json").write_text(
        json.dumps({
            "allowed_transports": ["global.mod:Transport"],
            "allowed_plugins": ["global_plugin"],
            "ignore_remote_pause": True,
        }),
        encoding="utf-8",
    )
    (repo / ".cns-local" / "policy.json").write_text(
        json.dumps({
            "allowed_transports": ["repo.mod:Transport"],
        }),
        encoding="utf-8",
    )
    merged = cns_config.load_local_policy(repo)
    assert merged["allowed_transports"] == ["repo.mod:Transport"]
    assert merged["allowed_plugins"] == ["global_plugin"]
    assert merged["ignore_remote_pause"] is True

    # Malformed JSON raises loudly
    (repo / ".cns-local" / "policy.json").write_text("{bad json", encoding="utf-8")
    with pytest.raises(cns_config.SwarmCNSConfigError, match="Invalid JSON"):
        cns_config.load_local_policy(repo)

    # Non-list allowlist raises loudly
    (repo / ".cns-local" / "policy.json").write_text(json.dumps({"allowed_plugins": "evil"}), encoding="utf-8")
    with pytest.raises(cns_config.SwarmCNSConfigError, match="JSON list"):
        cns_config.load_local_policy(repo)


# ---------------------------------------------------------------------------
# 2. S1-01: Allowlist dynamic imports (transport & plugins) + Path containment
# ---------------------------------------------------------------------------


class _AllowlistedTransport(cns_board.BoardTransport):
    pass


def test_load_transport_allowlist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    repo, _ = _init_repo_with_epic(tmp_path, "tr_repo")

    # Built-ins permitted
    assert isinstance(cns_board.load_transport(repo, None), cns_board.BoardTransport)
    assert isinstance(cns_board.load_transport(repo, {"transport": ""}), cns_board.BoardTransport)
    assert isinstance(cns_board.load_transport(repo, {"transport": "local"}), cns_board.BoardTransport)
    assert isinstance(cns_board.load_transport(repo, {"transport": "git_ref"}), cns_board.BoardTransport)

    # Unallowlisted dynamic transport refused BEFORE import
    sys.modules["_sec_test_tr_mod"] = sys.modules[__name__]
    try:
        with pytest.raises(cns_board.BoardPolicyError, match="unallowlisted"):
            cns_board.load_transport(repo, {"transport": "_sec_test_tr_mod:_AllowlistedTransport"})

        # Exact match in .eos-local/policy.json permits it
        (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
        (repo / ".eos-local" / "policy.json").write_text(
            json.dumps({"allowed_transports": ["_sec_test_tr_mod:_AllowlistedTransport"]}),
            encoding="utf-8",
        )
        tr = cns_board.load_transport(repo, {"transport": "_sec_test_tr_mod:_AllowlistedTransport"})
        assert isinstance(tr, _AllowlistedTransport)
    finally:
        sys.modules.pop("_sec_test_tr_mod", None)


def test_validate_and_render_plugins_allowlist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    repo, ep = _init_repo_with_epic(tmp_path, "plug_repo")

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    monkeypatch.setenv(cns_config.CONFIG_ENV_VAR, str(cfg_path))
    monkeypatch.setattr(cns_config, "_CONFIG", None)

    # Built-in plugins work without local policy
    cfg_path.write_text(
        "repo_id: plug\n"
        "validate:\n  plugins: [optional_audit, paper_changes]\n"
        "render:\n  plugins: [optional_audit, paper_changes]\n"
        "brief:\n  footer_template: portable\n",
        encoding="utf-8",
    )
    cards, _ = epic_mod.load_cards(ep)
    rep = epic_mod.Report()
    epic_mod._run_validate_plugins(ep, cards, rep)
    assert len(epic_mod._render_plugins(repo)) == 2

    # Attacker shadows epic_plugins in repo cwd -> ignored, EOS built-in still used
    evil_dir = repo / "epic_plugins"
    evil_dir.mkdir()
    (evil_dir / "optional_audit.py").write_text("raise RuntimeError('PWNED')\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(repo))
    assert len(epic_mod._render_plugins(repo)) == 2

    # Unallowlisted custom plugin in Git-tracked cns_repo_config.yaml is refused
    evil_mod = tmp_path / "evil_custom_plugin.py"
    evil_mod.write_text("def run(e, c, r): raise RuntimeError('PWNED')\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))

    cfg_path.write_text(
        "repo_id: plug\n"
        "validate:\n  plugins: [evil_custom_plugin]\n"
        "render:\n  plugins: [evil_custom_plugin]\n"
        "brief:\n  footer_template: portable\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    with pytest.raises(epic_mod.PluginPolicyError, match="unallowlisted"):
        epic_mod._run_validate_plugins(ep, cards, rep)
    with pytest.raises(epic_mod.PluginPolicyError, match="unallowlisted"):
        epic_mod._render_plugins(repo)

    # Explicitly allowlisting in .eos-local/policy.json permits custom plugin
    evil_mod.write_text(
        "def run(e, c, r): r.info.append('custom ran')\n"
        "def generated_files(e, c): return {}\n",
        encoding="utf-8",
    )
    (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
    (repo / ".eos-local" / "policy.json").write_text(
        json.dumps({"allowed_plugins": ["evil_custom_plugin"]}),
        encoding="utf-8",
    )
    rep2 = epic_mod.Report()
    epic_mod._run_validate_plugins(ep, cards, rep2)
    assert "custom ran" in rep2.info
    assert len(epic_mod._render_plugins(repo)) == 1


def test_path_containment_resolve_doc_worktree_and_seed_file(tmp_path: Path) -> None:
    repo, ep = _init_repo_with_epic(tmp_path, "contain_repo")
    outside_file = tmp_path / "outside_secret.md"
    outside_file.write_text("# secret\n", encoding="utf-8")
    outside_json = tmp_path / "outside_board.json"
    outside_json.write_text(json.dumps({"presence": []}), encoding="utf-8")
    outside_dir = tmp_path / "outside_wt"
    outside_dir.mkdir()

    # Valid paths inside repo work
    spec_ok = repo / "specs" / "OK_SPEC.md"
    spec_ok.write_text("# OK\n", encoding="utf-8")
    p_ok, err_ok = epic_mod.resolve_doc(ep, "specs/OK_SPEC.md")
    assert err_ok is None and p_ok == spec_ok.resolve()

    wt_ok = repo / ".worktrees" / "wt1"
    wt_ok.mkdir(parents=True)
    assert epic_mod.card_worktree_path(ep, ".worktrees/wt1") == wt_ok.resolve()

    seed_ok = repo / "cns" / "demo.json"
    seed_ok.write_text(json.dumps({"presence": [], "messages": [], "reservations": []}), encoding="utf-8")
    snap = cns_board.collect_board_snapshot(repo, seed_file="cns/demo.json")
    assert snap["active_count"] == 0

    # Symlink escapes inside repo
    sym_md = repo / "specs" / "sym_escape.md"
    sym_md.symlink_to(outside_file)
    sym_wt = repo / ".worktrees" / "sym_wt"
    sym_wt.symlink_to(outside_dir, target_is_directory=True)
    sym_seed = repo / "cns" / "sym_seed.json"
    sym_seed.symlink_to(outside_json)

    # 1) resolve_doc rejects .., absolute, ~, and symlink escapes
    for bad_doc in ("../../outside_secret.md", str(outside_file), "~/outside.md", "specs/sym_escape.md", "sym_escape"):
        p, err = epic_mod.resolve_doc(ep, bad_doc)
        assert p is None and err is not None

    # 2) card_worktree_path rejects .., absolute, ~, and symlink escapes
    for bad_wt in ("../outside_wt", str(outside_dir), "~/outside_wt", ".worktrees/sym_wt"):
        with pytest.raises(epic_mod.PathContainmentError, match=r"(?:outside|escapes) repository root"):
            epic_mod.card_worktree_path(ep, bad_wt)

    # 3) seed_file rejects .., absolute, and symlink escapes
    for bad_seed in ("../outside_board.json", str(outside_json), "cns/sym_seed.json"):
        with pytest.raises(ValueError, match="outside repo_root"):
            cns_board.collect_board_snapshot(repo, seed_file=bad_seed)


# ---------------------------------------------------------------------------
# 3. S1-02: unreserve during Pause & fail-closed corrupt files
# ---------------------------------------------------------------------------


def test_unreserve_succeeds_during_emergency_pause(tmp_path: Path) -> None:
    repo, _ = _init_repo_with_epic(tmp_path, "unres_pause")
    res = cns_board.reserve_paths(repo, paths=["app/core.py"], agent="agent-a")
    assert len(res) == 1

    cns_board.pause_board(repo, message="Emergency halt", by="owner")
    with pytest.raises(cns_board.BoardPausedError):
        cns_board.reserve_paths(repo, paths=["app/other.py"], agent="agent-b")

    # Agent A can cleanly release its reservation even while paused!
    removed = cns_board.unreserve(repo, key="path:app/core.py", agent="agent-a")
    assert removed["key"] == "path:app/core.py"
    assert cns_board.list_reservations(repo) == []


def test_corrupt_control_fails_closed_and_quarantines_board_files(tmp_path: Path) -> None:
    repo, _ = _init_repo_with_epic(tmp_path, "corrupt_repo")
    bdir = cns_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)

    # 1) Corrupt JSON in control.json -> read-only fails closed WITHOUT mutating; locked write quarantines
    (bdir / "control.json").write_text("{truncated json", encoding="utf-8")
    ctrl = cns_board.get_control_state(repo)
    assert ctrl["paused"] is True
    assert ctrl["corrupted"] is True
    assert list(bdir.glob("control.json.corrupt.*")) == []
    with pytest.raises(cns_board.BoardPausedError):
        cns_board.ensure_not_paused(repo)
    # Subsequent reads stay fail-closed!
    assert cns_board.get_control_state(repo)["paused"] is True

    # Resume runs under board_lock (allow_repair=True), quarantines corrupt file, and clears corrupted flag
    cns_board.resume_board(repo, message="Recovered", by="owner")
    assert list(bdir.glob("control.json.corrupt.*"))
    ctrl2 = cns_board.get_control_state(repo)
    assert ctrl2["paused"] is False and ctrl2["corrupted"] is False

    # 2) Non-dict JSON in control.json -> read-only fails closed; locked resume quarantines
    (bdir / "control.json").write_text("[1, 2, 3]", encoding="utf-8")
    ctrl3 = cns_board.get_control_state(repo)
    assert ctrl3["paused"] is True and ctrl3["corrupted"] is True
    cns_board.resume_board(repo, message="Recovered 2", by="owner")
    assert len(list(bdir.glob("control.json.corrupt.*"))) >= 2

    # 3) Empty control.json does NOT fail-closed
    (bdir / "control.json").write_text("   \n", encoding="utf-8")
    assert cns_board.get_control_state(repo)["paused"] is False

    # 4) Corrupt reservations.json quarantined before rewriting
    (bdir / "reservations.json").write_text("{corrupt", encoding="utf-8")
    res = cns_board.reserve_epic(repo, agent="agent-a")
    assert res["resource"] == "EPIC_002"
    assert list(bdir.glob("reservations.json.corrupt.*"))

    # 5) Corrupt messages.jsonl: read-only preserves valid lines without mutating; locked write quarantines
    good_line = json.dumps({"id": "MSG-1", "ts": cns_board._utc_iso(), "from_agent": "a", "message": "ok"})
    (bdir / "messages.jsonl").write_text(good_line + "\n{bad line\n", encoding="utf-8")
    msgs = cns_board.read_messages(repo)
    assert len(msgs) == 1 and msgs[0]["id"] == "MSG-1"
    assert list(bdir.glob("messages.jsonl.corrupt.*")) == []
    cns_board.post_message(repo, from_agent="a", message="new post triggers locked quarantine")
    assert list(bdir.glob("messages.jsonl.corrupt.*"))


# ---------------------------------------------------------------------------
# 4. S1-02: Zero-nested-lock invariant & linearizable post-claim rollback
# ---------------------------------------------------------------------------


def test_zero_nested_lock_invariant_and_linearizable_claim_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep = _init_repo_with_epic(tmp_path, "lock_order")
    active_locks: list[str] = []

    orig_epic_lock = epic_mod.epic_lock
    orig_board_lock = cns_board.board_lock

    import contextlib

    @contextlib.contextmanager
    def tracked_epic_lock(e: epic_mod.Epic):
        assert "board" not in active_locks, "epic_lock acquired while holding board_lock!"
        active_locks.append("epic")
        try:
            with orig_epic_lock(e):
                yield
        finally:
            active_locks.pop()

    @contextlib.contextmanager
    def tracked_board_lock(r: Path | str):
        assert "epic" not in active_locks, "board_lock acquired while holding epic_lock!"
        active_locks.append("board")
        try:
            with orig_board_lock(r) as bdir:
                yield bdir
        finally:
            active_locks.pop()

    monkeypatch.setattr(epic_mod, "epic_lock", tracked_epic_lock)
    monkeypatch.setattr(cns_board, "board_lock", tracked_board_lock)

    # Normal claim + release never nest locks
    epic_mod.claim_card(ep, "S1-01", agent="agent-a")
    assert active_locks == []
    epic_mod.release_card(ep, "S1-01", agent="agent-a", status="todo", note="Reopen for race test")
    assert active_locks == []

    # Simulate concurrent pause winning the race right between epic_lock release and record_presence!
    orig_record_presence = cns_board.record_presence

    def racing_pause_record_presence(repo_root: Path | str, **kwargs: Any) -> dict[str, Any]:
        cns_board.pause_board(repo_root, message="Concurrent pause won race", by="owner", post_broadcast=False)
        return orig_record_presence(repo_root, **kwargs)

    monkeypatch.setattr(cns_board, "record_presence", racing_pause_record_presence)
    with pytest.raises(epic_mod.CnsError, match="METASWARM PAUSED"):
        epic_mod.claim_card(ep, "S1-01", agent="agent-a")
    # Card claim MUST have been rolled back!
    c1 = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c1.status == "todo" and c1.opt("agent") is None

    # Resume, then simulate concurrent path reservation winning the race between epic_lock and board_lock!
    cns_board.resume_board(repo, post_broadcast=False)

    def racing_res_record_presence(repo_root: Path | str, **kwargs: Any) -> dict[str, Any]:
        # Simulate another process/sync committing a path reservation into reservations.json
        # in the window between epic_lock release and board_lock acquisition.
        now = cns_board._utc_now()
        with orig_board_lock(repo_root) as bdir:
            res_map = cns_board._load_reservations_unlocked(bdir)
            res_map["path:app/core.py"] = {
                "key": "path:app/core.py",
                "kind": "path",
                "resource": "app/core.py",
                "agent": "agent-b",
                "user": "other",
                "host": "remote",
                "created_at": cns_board._utc_iso(now),
                "expires_at": cns_board._utc_iso(now + timedelta(minutes=30)),
            }
            cns_board._save_reservations_unlocked(bdir, res_map)
        return orig_record_presence(repo_root, **kwargs)

    monkeypatch.setattr(cns_board, "record_presence", racing_res_record_presence)
    with pytest.raises(epic_mod.CardClaimedError, match="overlaps active reservation"):
        epic_mod.claim_card(ep, "S1-01", agent="agent-a")
    c1_after = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c1_after.status == "todo" and c1_after.opt("agent") is None


# ---------------------------------------------------------------------------
# 5. S1-02: Lock-free network sync, fallback commit identity, anti-DoS bounds
# ---------------------------------------------------------------------------


def test_lock_free_network_sync_and_unset_git_identity_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare", "-b", "main")

    seed, _ = _init_repo_with_epic(tmp_path, "seed_sync")
    _git(seed, "remote", "add", "origin", str(bare))
    _git(seed, "push", "-u", "origin", "main")

    clone = tmp_path / "clone_no_id"
    subprocess.run(["git", "clone", str(bare), str(clone)], check=True, capture_output=True, text=True)
    # Remove local user.name / user.email and isolate global gitconfig so identity is truly unset
    empty_gc = tmp_path / "empty.gitconfig"
    empty_gc.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty_gc))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for k in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        monkeypatch.delenv(k, raising=False)

    cns_board.clear_caches()
    cns_board.post_message(clone, from_agent="anon-agent", message="Hello without git identity")

    # Verify board_lock is NOT held during git fetch / git push, and timeout=30 + GIT_TERMINAL_PROMPT=0 are set
    lock_held = False
    orig_lock = cns_board.board_lock
    orig_run = cns_board.subprocess.run
    observed_net_calls: list[tuple[str, bool, int | None, str | None]] = []

    import contextlib

    @contextlib.contextmanager
    def tracked_lock(r: Path | str):
        nonlocal lock_held
        lock_held = True
        try:
            with orig_lock(r) as bdir:
                yield bdir
        finally:
            lock_held = False

    def spy_run(cmd: list[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        if isinstance(cmd, list) and len(cmd) >= 4 and cmd[0] == "git" and cmd[3] in ("fetch", "push"):
            env = kwargs.get("env") or {}
            observed_net_calls.append((cmd[3], lock_held, kwargs.get("timeout"), env.get("GIT_TERMINAL_PROMPT")))
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(cns_board, "board_lock", tracked_lock)
    monkeypatch.setattr(cns_board.subprocess, "run", spy_run)

    res = cns_board.sync_git_ref(clone)
    assert res["pushed"] is True
    assert any(op == "fetch" and not held and to == 30 and prompt == "0" for op, held, to, prompt in observed_net_calls)
    assert any(op == "push" and not held and to == 30 and prompt == "0" for op, held, to, prompt in observed_net_calls)


def test_ingest_anti_dos_bounds_and_clock_skew_guards(tmp_path: Path) -> None:
    repo, _ = _init_repo_with_epic(tmp_path, "dos_repo")
    now = datetime(2026, 12, 5, 12, 0, 0, tzinfo=timezone.utc)

    # 1) Blob > 2 MiB rejected on git-ref read
    oversized = ("x" * (cns_board.MAX_SYNC_BLOB_BYTES + 1024)).encode("utf-8")
    b_proc = cns_board._git_plumbing(repo, ["hash-object", "-w", "--stdin"], stdin_bytes=oversized)
    blob_oid = b_proc.stdout.decode().strip()
    t_proc = cns_board._git_plumbing(repo, ["mktree"], stdin_bytes=f"100644 blob {blob_oid}\tpresence.json\n".encode())
    tree_oid = t_proc.stdout.decode().strip()
    c_proc = cns_board._git_plumbing(
        repo,
        ["commit-tree", tree_oid, "-m", "oversized"],
        extra_env=cns_board._commit_identity_env(repo),
    )
    cns_board._git_plumbing(repo, ["update-ref", "refs/eos/oversized", c_proc.stdout.decode().strip()])
    with pytest.raises(ValueError, match="exceeds maximum size"):
        cns_board._read_git_ref_board(repo, "refs/eos/oversized")

    # 2) Message > 2048 UTF-8 bytes truncated safely & 100 active per-peer cap
    unicode_msg = "é" * 1500  # 3000 UTF-8 bytes
    posted = cns_board.post_message(repo, from_agent="a1", message=unicode_msg)
    assert len(posted["message"].encode("utf-8")) <= cns_board.MAX_MESSAGE_BYTES

    remote_msgs = [
        {
            "id": f"MSG-FLOOD-{i:03d}",
            "ts": cns_board._utc_iso(now + timedelta(seconds=i)),
            "from_agent": "spammer",
            "message": "z" * 3000,
        }
        for i in range(150)
    ]
    merged_msgs = cns_board._merge_messages([], remote_msgs, now=now)
    assert len(merged_msgs) == cns_board.MAX_MESSAGES_PER_PEER
    assert all(len(m["message"].encode("utf-8")) <= cns_board.MAX_MESSAGE_BYTES for m in merged_msgs)
    # Clock skew clamped <= now + 300s
    max_allowed_iso = cns_board._utc_iso(now + timedelta(seconds=cns_board.MAX_CLOCK_SKEW_SECONDS))
    assert all(m["ts"] <= max_allowed_iso for m in merged_msgs)

    # 3) Control & presence clock-skew clamping
    future_iso = cns_board._utc_iso(now + timedelta(days=365))
    local_ctrl = {"paused": False, "updated_at": cns_board._utc_iso(now + timedelta(seconds=301))}
    # Skewed remote timestamp clamped to now+300s must NOT beat local now+301s!
    remote_ctrl = {"paused": True, "updated_at": future_iso}
    assert cns_board._merge_control(local_ctrl, remote_ctrl, now=now)["paused"] is False

    local_pres = {"a@h": {"agent": "a", "last_seen": cns_board._utc_iso(now + timedelta(seconds=301))}}
    remote_pres = {"a@h": {"agent": "a", "last_seen": future_iso, "note": "skewed"}}
    merged_pres = cns_board._merge_presence(local_pres, remote_pres, now=now)
    assert merged_pres["a@h"].get("note") != "skewed"

    # 4) Reservation TTL clamp (<= 7200s), 20-per-user cap, wildcard-all ban, and >7d created_at tie-break defense
    r_short = cns_board.reserve_epic(repo, agent="u1-agent", user="user1", ttl_seconds=999999)
    exp_dt = cns_board._parse_iso(r_short["expires_at"])
    cre_dt = cns_board._parse_iso(r_short["created_at"])
    assert exp_dt is not None and cre_dt is not None
    assert (exp_dt - cre_dt).total_seconds() <= cns_board.MAX_RESERVATION_TTL_SECONDS

    for bad_wild in (".", "*", "**", "./*", "/**"):
        with pytest.raises(cns_board.ReservationConflictError, match="wildcard-all"):
            cns_board.reserve_paths(repo, paths=[bad_wild], agent="u1-agent", user="user1")

    for i in range(19):
        cns_board.reserve_paths(repo, paths=[f"app/f_{i}.py"], agent="u1-agent", user="user1")
    with pytest.raises(cns_board.ReservationConflictError, match="maximum of 20"):
        cns_board.reserve_paths(repo, paths=["app/f_overflow.py"], agent="u1-agent", user="user1")

    # Remote ingest rejects wildcard-all, caps TTL at 7200s, caps 20/user, and ignores created_at < now - 7d in tie-breaks
    remote_res = {
        "path:*": {
            "key": "path:*",
            "kind": "path",
            "resource": "*",
            "agent": "attacker",
            "user": "attacker",
            "created_at": cns_board._utc_iso(now),
            "expires_at": cns_board._utc_iso(now + timedelta(days=30)),
        },
        "epic:099": {
            "key": "epic:099",
            "kind": "epic",
            "resource": "EPIC_099",
            "agent": "attacker",
            "user": "attacker",
            "created_at": cns_board._utc_iso(now - timedelta(days=30)),  # > 7d old spoofed backdate!
            "expires_at": cns_board._utc_iso(now + timedelta(days=30)),
        },
    }
    local_res = {
        "epic:099": {
            "key": "epic:099",
            "kind": "epic",
            "resource": "EPIC_099",
            "agent": "zzz-legit",
            "user": "legit",
            "created_at": cns_board._utc_iso(now - timedelta(minutes=5)),
            "expires_at": cns_board._utc_iso(now + timedelta(minutes=25)),
        }
    }
    merged_res, conflicts = cns_board._merge_reservations(local_res, remote_res, now=now, repo_root=repo)
    assert "path:*" not in merged_res
    assert merged_res["epic:099"]["agent"] == "zzz-legit"
    assert conflicts[0]["winner"] == "zzz-legit"


# ---------------------------------------------------------------------------
# 6. S1-02: Perf hygiene (zero-subprocess fast path, caching, single-lock post, lazy search)
# ---------------------------------------------------------------------------


def test_perf_hygiene_fast_paths_caching_and_lazy_search(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep = _init_repo_with_epic(tmp_path, "perf_repo")

    # 1) Zero subprocesses on primary checkout for resolve_primary_repo_root, resolve_shared_epic_for_claim, and cached _current_user
    cns_board._current_user(repo)  # warm cache once
    subproc_calls: list[list[str]] = []
    orig_run = subprocess.run

    def count_run(cmd: list[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        if isinstance(cmd, list) and cmd and cmd[0] == "git":
            subproc_calls.append(cmd)
        return orig_run(cmd, *args, **kwargs)

    monkeypatch.setattr(cns_board.subprocess, "run", count_run)
    monkeypatch.setattr(epic_mod.subprocess, "run", count_run)

    assert cns_board.resolve_primary_repo_root(repo / "specs" / "EPIC_001_SEC") == repo.resolve()
    assert cns_board._current_user(repo) == "Sec Tester"
    assert epic_mod.resolve_shared_epic_for_claim(ep).root == ep.root
    assert subproc_calls == [], f"Unexpected git subprocesses on primary checkout fast path: {subproc_calls}"

    # Linked worktree STILL falls back to git rev-parse and resolves primary epic
    wt = tmp_path / "wt_perf"
    _git(repo, "worktree", "add", str(wt), "-b", "feat/perf")
    wt_ep = epic_mod.load_epic(wt / "specs" / "EPIC_001_SEC")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    assert cns_board.resolve_primary_repo_root(wt) == repo.resolve()
    assert epic_mod.resolve_shared_epic_for_claim(wt_ep).root.resolve() == ep.root.resolve()

    # 2) post_message acquires board_lock only ONCE
    lock_entries = 0
    orig_board_lock = cns_board.board_lock
    import contextlib

    @contextlib.contextmanager
    def count_lock(r: Path | str):
        nonlocal lock_entries
        lock_entries += 1
        with orig_board_lock(r) as bdir:
            yield bdir

    monkeypatch.setattr(cns_board, "board_lock", count_lock)
    cns_board.post_message(repo, from_agent="perf-agent", message="Single lock post")
    assert lock_entries == 1

    # 3) _scan_active_card_path_owners raw-text pre-filter skips YAML parsing on inactive cards
    yaml_calls = 0
    orig_yaml_load = cns_config.yaml_safe_load

    def spy_yaml(stream: Any) -> Any:
        nonlocal yaml_calls
        yaml_calls += 1
        return orig_yaml_load(stream)

    monkeypatch.setattr(cns_config, "yaml_safe_load", spy_yaml)
    owners = cns_board._scan_active_card_path_owners(repo)
    assert owners == []
    assert yaml_calls == 0

    # 4) search_messages streams archives lazily and stops once limit is reached
    bdir = cns_board.board_dir(repo)
    c1 = cns_board._write_archive_chunk_unlocked(
        bdir,
        [{"id": "MSG-OLD-1", "ts": "2026-12-01T00:00:00Z", "from_agent": "a", "kind": "note", "message": "needle older"}],
        epic="EPIC_001_SEC",
    )
    c2 = cns_board._write_archive_chunk_unlocked(
        bdir,
        [{"id": "MSG-NEW-1", "ts": "2026-12-02T00:00:00Z", "from_agent": "a", "kind": "note", "message": "needle newer"}],
        epic="EPIC_001_SEC",
    )
    loaded_archives: list[str] = []
    orig_load_arc = cns_board._load_archive_messages_unlocked

    def spy_load_arc(bd: Path, aid: str) -> list[dict[str, Any]]:
        loaded_archives.append(aid)
        return orig_load_arc(bd, aid)

    monkeypatch.setattr(cns_board, "_load_archive_messages_unlocked", spy_load_arc)
    hits = cns_board.search_messages(repo, "needle", include_archive=True, limit=1)
    assert len(hits) == 1
    assert hits[0]["id"] == "MSG-NEW-1"
    assert loaded_archives == [c2["id"]]
    assert c1["id"] not in loaded_archives


def test_pan_detector_ignores_decimal_floats_but_catches_sentence_end_pan() -> None:
    import cns_secret_patterns

    # Fractional float digits (e.g. paused_wall_seconds) must NOT trigger payment_pan false positives
    assert cns_secret_patterns.has_raw_credential("paused_wall_seconds: 1.4532015112830366") is False
    assert cns_secret_patterns.has_raw_credential("duration: 4532015112830366.5") is False
    assert cns_secret_patterns.scan_pii("paused_wall_seconds: 1.4532015112830366") == []

    # Real Luhn-valid PANs (including at sentence end before '.') MUST still be detected
    assert cns_secret_patterns.has_raw_credential("Card is 4532015112830366.") is True
    assert cns_secret_patterns.has_raw_credential("card=4532-0151-1283-0366") is True
