"""Comprehensive tests for SwarmCNS v2.3.0 Single-Orchestrator Background Swarm Chains (046_001_CHN)."""

from __future__ import annotations

import ast
import itertools
import json
import os
import plistlib
import signal
import stat
import subprocess
import sys
import time
import types
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_chain  # noqa: E402
import cns_sentinel  # noqa: E402
import cns_service  # noqa: E402
import cns_worktree  # noqa: E402


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed in {cwd}: {proc.stderr or proc.stdout}")
    return proc


def _init_repo(tmp_path: Path, name: str = "chain_repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "chain-test@example.com")
    _git(repo, "config", "user.name", "Chain Test")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.eos-local/\n.eos-board/\n", encoding="utf-8")
    (repo / "README.md").write_text("# Chain Test Repo\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "README.md")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _make_manifest(
    chain_id: str = "demo-chain",
    *,
    streams: list[dict[str, Any]] | None = None,
    max_streams: int = 8,
    max_concurrent: int = 2,
    worktree_mode: str = "isolated",
    mode: str = "background",
    visibility: str = "public",
    halt_on_blocked: bool = True,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "chain_id": chain_id,
        "title": f"Test Chain {chain_id}",
        "mode": mode,
        "adapter": "print_only" if mode == "background" else ("antigravity" if mode == "chats" else "notify_only"),
        "max_streams": max_streams,
        "max_concurrent": max_concurrent,
        "poll_interval_seconds": 15,
        "require_ci_green": False,
        "verify_head": False,
        "halt_on_blocked": halt_on_blocked,
        "worktree_mode": worktree_mode,
        "visibility": visibility,
        "streams": streams
        if streams is not None
        else [
            {
                "id": "s1",
                "title": "Stream 1",
                "depends_on": [],
                "adapter": "print_only",
                "owns_paths": ["src/a/"],
                "timeout_seconds": 60,
                "prompt": "Run stream 1",
            }
        ],
    }


def _wait_for_pid_exit(pid: int, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return True
        # Check /proc on Linux or waitpid(WNOHANG) if direct child
        try:
            wpid, _ = os.waitpid(pid, os.WNOHANG)
            if wpid == pid:
                return True
        except ChildProcessError:
            pass
        time.sleep(0.02)
    return False


# ---------------------------------------------------------------------------
# 1. Static Hygiene & Required Exports
# ---------------------------------------------------------------------------


def test_cns_chain_static_hygiene_and_exports() -> None:
    expected_exports = {
        "evaluate_chain_launch_gate",
        "CHAIN_UPSTREAM_STATES",
        "CHAIN_LAUNCH_DECISIONS",
        "plan_chain",
        "approve_chain",
        "tick_chain",
        "start_chain",
        "watch_chain",
        "get_chain_status",
        "cancel_chain",
        "run_stream_trampoline",
        "collect_active_chain_pgids",
        "setup_chain_service",
    }
    for name in expected_exports:
        assert hasattr(cns_chain, name), f"Missing required export {name}"

    src_path = FRAMEWORK / "cns_chain.py"
    src = src_path.read_text(encoding="utf-8")
    tree = ast.parse(src, str(src_path))
    banned_roots = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "xmlrpc", "requests", "httpx", "aiohttp", "modules"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned_roots
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned_roots
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    raise AssertionError(f"shell=True forbidden at line {node.lineno}")
        elif isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                if node.type is None or (isinstance(node.type, ast.Name) and node.type.id in ("Exception", "BaseException")):
                    raise AssertionError(f"Silent broad except:pass at line {node.lineno}")

    assert "osascript" not in src.lower()
    assert "epicos.dev" not in src.lower()
    assert "agpl" not in src.lower()


# ---------------------------------------------------------------------------
# 2. Pure Formalizable 512-State Gate Matrix
# ---------------------------------------------------------------------------


def test_evaluate_chain_launch_gate_all_512_states() -> None:
    seen: set[str] = set()
    combos = list(itertools.product([False, True], repeat=7))
    assert len(combos) * len(cns_chain.CHAIN_UPSTREAM_STATES) == 512

    for approved, ks_frozen, paused, within_limit, within_conc, wt_ready, adapter_ok in combos:
        for ust in cns_chain.CHAIN_UPSTREAM_STATES:
            dec = cns_chain.evaluate_chain_launch_gate(
                approved_digest_valid=approved,
                kill_switch_or_frozen=ks_frozen,
                board_paused=paused,
                upstream_state=ust,
                within_stream_limit=within_limit,
                within_concurrency_cap=within_conc,
                worktree_ready=wt_ready,
                adapter_allowed=adapter_ok,
            )
            assert dec in cns_chain.CHAIN_LAUNCH_DECISIONS
            seen.add(dec)

            if ks_frozen:
                assert dec == "deny_kill_switch"
            elif not approved:
                assert dec == "deny_unapproved_or_drifted"
            elif paused:
                assert dec == "deny_board_paused"
            elif ust == "blocked":
                assert dec == "halt_upstream_blocked"
            elif ust == "awaiting_decision":
                assert dec == "wait_human_decision"
            elif ust == "pending":
                assert dec == "wait_upstream_pending"
            elif not within_limit:
                assert dec == "deny_max_streams"
            elif not within_conc:
                assert dec == "wait_concurrency_cap"
            elif not wt_ready:
                assert dec == "deny_worktree_not_ready"
            elif not adapter_ok:
                assert dec == "deny_adapter_disallowed"
            else:
                assert dec == "allow_launch"

    assert seen == set(cns_chain.CHAIN_LAUNCH_DECISIONS)
    # Fail closed on unknown upstream_state
    assert cns_chain.evaluate_chain_launch_gate(True, False, False, "unknown_state", True, True, True, True) != "allow_launch"


# ---------------------------------------------------------------------------
# 3. Manifest Validation, DAG, PRIV-06 Inheritance & Example Manifests
# ---------------------------------------------------------------------------


def test_example_manifests_validate_and_plan(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "examples_repo")
    for fname in ("two-wave-demo.json", "parallel-three-stream-demo.json"):
        mpath = ROOT / "examples" / "chains" / fname
        assert mpath.is_file()
        res = cns_chain.plan_chain(repo, manifest_path=mpath, save=False)
        assert res["ok"] is True
        assert res["saved"] is False
        assert len(res["manifest_sha256"]) == 64
        assert not (repo / ".cns-board" / "chains" / f"{res['chain_id']}.json").exists()


def test_manifest_validation_dag_owns_paths_limits_and_priv06(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "val_repo")

    # Bad ID
    with pytest.raises(cns_chain.ChainValidationError):
        cns_chain.plan_chain(repo, _make_manifest("../bad"))

    # Limits: max_streams > 32, max_concurrent > 8
    with pytest.raises(cns_chain.ChainValidationError):
        cns_chain.plan_chain(repo, _make_manifest("bad-lim", max_streams=33))
    with pytest.raises(cns_chain.ChainValidationError):
        cns_chain.plan_chain(repo, _make_manifest("bad-conc", max_concurrent=9))

    # Cycle detection (Kahn)
    cyclic = _make_manifest(
        "cyclic",
        streams=[
            {"id": "a", "depends_on": ["b"], "adapter": "print_only", "owns_paths": ["a/"], "prompt": "a"},
            {"id": "b", "depends_on": ["a"], "adapter": "print_only", "owns_paths": ["b/"], "prompt": "b"},
        ],
    )
    with pytest.raises(cns_chain.ChainValidationError, match="Cycle"):
        cns_chain.plan_chain(repo, cyclic)

    # Concurrent overlapping owns_paths rejected when max_concurrent > 1
    overlap = _make_manifest(
        "overlap",
        max_concurrent=2,
        streams=[
            {"id": "s1", "depends_on": [], "adapter": "print_only", "owns_paths": ["src/"], "prompt": "1"},
            {"id": "s2", "depends_on": [], "adapter": "print_only", "owns_paths": ["src/sub/file.py"], "prompt": "2"},
        ],
    )
    with pytest.raises(cns_chain.ChainValidationError, match="overlapping owns_paths"):
        cns_chain.plan_chain(repo, overlap)

    # Overlapping owns_paths allowed when sequenced via depends_on or max_concurrent == 1
    sequenced = _make_manifest(
        "sequenced",
        max_concurrent=2,
        streams=[
            {"id": "s1", "depends_on": [], "adapter": "print_only", "owns_paths": ["src/"], "prompt": "1"},
            {"id": "s2", "depends_on": ["s1"], "adapter": "print_only", "owns_paths": ["src/sub/file.py"], "prompt": "2"},
        ],
    )
    assert cns_chain.plan_chain(repo, sequenced)["ok"] is True

    # worktree_mode == "none" clamps max_concurrent to 1
    wt_none = _make_manifest("wt-none", worktree_mode="none", max_concurrent=4)
    planned_none = cns_chain.plan_chain(repo, wt_none)
    assert planned_none["max_concurrent"] == 1

    # PRIV-06 fail-closed inheritance from private epic via cns_privacy.is_epic_in_private_stream()
    priv_epic = repo / ".cns-local" / "private" / "EPIC_999_PRV"
    (priv_epic / "_cns").mkdir(parents=True, exist_ok=True)
    (priv_epic / "_cns" / "EPIC.md").write_text("---\nid: EPIC_999_PRV\nvisibility: local_private\n---\n", encoding="utf-8")
    priv_manifest = _make_manifest(
        "priv-inherit",
        visibility="public",
        streams=[
            {
                "id": "s1",
                "epic": ".cns-local/private/EPIC_999_PRV",
                "depends_on": [],
                "adapter": "print_only",
                "owns_paths": ["docs/"],
                "prompt": "secret epic work",
            }
        ],
    )
    planned_priv = cns_chain.plan_chain(repo, priv_manifest)
    assert planned_priv["visibility"] == "local_private"


# ---------------------------------------------------------------------------
# 4. TOCTOU Approval Drift Rejection & 0o600 O_NOFOLLOW
# ---------------------------------------------------------------------------


def test_toctou_approval_and_drift_rejection(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "toctou_repo")
    m = _make_manifest("toctou-demo")
    plan = cns_chain.plan_chain(repo, m, save=True)
    sha = plan["manifest_sha256"]

    # Wrong SHA fails
    with pytest.raises(cns_chain.ChainApprovalError):
        cns_chain.approve_chain(repo, "toctou-demo", confirm_sha="00000000")

    # Approve exact SHA prefix -> 0o600 .approved.json
    app = cns_chain.approve_chain(repo, "toctou-demo", confirm_sha=sha[:12])
    apath = Path(app["approved_path"])
    assert apath.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(apath.stat().st_mode) == 0o600

    # Mutate draft manifest on disk after approval -> tick MUST deny_unapproved_or_drifted
    dpath = Path(plan["draft_path"])
    tampered = dpath.read_text(encoding="utf-8").replace("Run stream 1", "Tampered prompt!")
    dpath.write_text(tampered, encoding="utf-8")

    tick_res = cns_chain.tick_chain(repo, chain_id="toctou-demo")
    assert tick_res["ok"] is False
    assert tick_res["decision"] == "deny_unapproved_or_drifted"
    assert tick_res["launched"] == []


# ---------------------------------------------------------------------------
# 5. Adapter Argv, Env Scrubbing, Safe PATH & Reporting Protocol Footer
# ---------------------------------------------------------------------------


def test_adapter_contracts_env_scrubbing_safe_path_and_footer(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "adapter_repo")
    wt = tmp_path / "wt"
    wt.mkdir()

    assert cns_chain.resolve_adapter_argv("claude") == (
        "claude", "-p", "--permission-mode", "acceptEdits", "--output-format", "json"
    )
    assert cns_chain.resolve_adapter_argv("claude-code") == cns_chain.resolve_adapter_argv("claude")
    assert cns_chain.resolve_adapter_argv("codex") == ("codex", "exec", "-s", "workspace-write", "-")
    assert cns_chain.resolve_adapter_argv("chatgpt") == cns_chain.resolve_adapter_argv("codex")
    assert cns_chain.resolve_adapter_argv("openai-codex") == cns_chain.resolve_adapter_argv("codex")
    assert cns_chain.resolve_adapter_argv("gemini") == ("gemini", "-p", "", "--approval-mode", "auto_edit")
    assert cns_chain.resolve_adapter_argv("cursor-agent") == ("cursor-agent", "-p", "--output-format", "json")
    assert cns_chain.resolve_adapter_argv("opencode") == ("opencode", "run")

    with pytest.raises(cns_chain.ChainValidationError):
        cns_chain.normalize_adapter_name("cursor")
    with pytest.raises(cns_chain.ChainValidationError):
        cns_chain.normalize_adapter_name("agent")
    assert cns_chain.is_adapter_allowed_for_mode("antigravity", "background") is False
    assert cns_chain.is_adapter_allowed_for_mode("antigravity", "chats") is True

    # Unconditional credential scrubbing (even if requested in allow_env!)
    base_env = {
        "PATH": f".::relative/bin:{repo}/bin:{wt}/tools:/usr/bin:/bin",
        "HOME": "/tmp/home",
        "GH_TOKEN": "ghp_secret123",
        "MY_CUSTOM_API_KEY": "sk_secret",
        "SVC_CREDENTIALS": "creds",
        "DB_PASSWORD": "pw",
        "SAFE_FEATURE_FLAG": "on",
    }
    env = cns_chain.build_chain_runner_env(
        primary_root=repo,
        worktree_path=wt,
        chain_id="demo",
        stream_id="s1",
        run_id="run-1",
        receipt_path=repo / ".cns-local" / "chains" / "receipts" / "demo" / "s1.followons.json",
        worktree_mode="isolated",
        allow_env=["GH_TOKEN", "MY_CUSTOM_API_KEY", "SVC_CREDENTIALS", "DB_PASSWORD", "SAFE_FEATURE_FLAG"],
        base_env=base_env,
    )
    assert "GH_TOKEN" not in env
    assert "MY_CUSTOM_API_KEY" not in env
    assert "SVC_CREDENTIALS" not in env
    assert "DB_PASSWORD" not in env
    assert env["SAFE_FEATURE_FLAG"] == "on"
    assert env["CNS_CHAIN_RECEIPT_PATH"].endswith("s1.followons.json")
    path_parts = env["PATH"].split(os.pathsep)
    assert "." not in path_parts
    assert "relative/bin" not in path_parts
    assert f"{repo}/bin" not in path_parts
    assert f"{wt}/tools" not in path_parts
    assert "/usr/bin" in path_parts

    footer = cns_chain.build_reporting_protocol_footer(
        chain_id="demo",
        stream_id="s1",
        run_id="run-1",
        receipt_path=Path(env["CNS_CHAIN_RECEIPT_PATH"]),
    )
    assert "CNS_CHAIN_RECEIPT_PATH" in footer
    assert "```cns-followons" in footer


# ---------------------------------------------------------------------------
# 6. Worktree Helper + 3+ Concurrent Streams + Fake CLI + Upstream Branch
# ---------------------------------------------------------------------------


def test_spawn_chain_worktree_and_base_from_upstream(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "wt_chain_repo")
    wt1 = cns_worktree.spawn_chain_worktree(repo, "c1", "s1")
    assert wt1["branch"] == "cns-chain/c1/s1"
    wt1_path = Path(wt1["worktree"])
    (wt1_path / "from_s1.txt").write_text("hello from s1\n", encoding="utf-8")
    _git(wt1_path, "add", "from_s1.txt")
    _git(wt1_path, "commit", "-m", "s1 work")

    # Downstream stream propagates from clean committed upstream branch
    wt2 = cns_worktree.spawn_chain_worktree(
        repo,
        "c1",
        "s2",
        upstream_branch=wt1["branch"],
        upstream_worktree=wt1_path,
    )
    assert wt2["propagated_from_upstream"] is True
    assert wt2["branch"] == "cns-chain/c1/s2"
    assert (Path(wt2["worktree"]) / "from_s1.txt").is_file()

    # Dirty upstream worktree falls back safely to HEAD
    (wt1_path / "dirty.txt").write_text("uncommitted", encoding="utf-8")
    wt3 = cns_worktree.spawn_chain_worktree(
        repo,
        "c1",
        "s3",
        upstream_branch=wt1["branch"],
        upstream_worktree=wt1_path,
    )
    assert wt3["propagated_from_upstream"] is False
    assert not (Path(wt3["worktree"]) / "from_s1.txt").exists()


def test_three_concurrent_print_only_streams_and_fan_in(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "parallel3_repo")
    m = json.loads((ROOT / "examples" / "chains" / "parallel-three-stream-demo.json").read_text(encoding="utf-8"))
    plan = cns_chain.plan_chain(repo, m, save=True)
    res = cns_chain.start_chain(
        repo,
        "parallel-three-stream-demo",
        approve_sha=plan["manifest_sha256"][:16],
        watch=True,
        interval_seconds=0.1,
        max_ticks=80,
    )
    assert res["status"] == "completed"
    state = res["state"]
    assert state is not None
    for sid in ("stream-alpha", "stream-beta", "stream-gamma", "stream-integrate"):
        srec = state["streams"][sid]
        assert srec["status"] == "completed"
        assert srec["exit_code"] == 0
        assert srec["branch"] == f"cns-chain/parallel-three-stream-demo/{sid}"
        assert Path(srec["worktree_path"]).is_dir()
        receipt = repo / ".cns-local" / "chains" / "receipts" / "parallel-three-stream-demo" / f"{sid}.exit.json"
        assert receipt.is_file()
        if os.name != "nt":
            assert stat.S_IMODE(receipt.stat().st_mode) == 0o600
            assert stat.S_IMODE(Path(srec["stdout_log"]).stat().st_mode) == 0o600
        # pidlock released after completion
        assert not cns_chain._is_pidlock_held(repo, srec["pidlock_path"])


def test_fake_cli_trampoline_stdin_env_and_lazy_followon_ingest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "fakecli_repo")
    fake_bin = tmp_path / "external_bin"
    fake_bin.mkdir()
    capture_json = tmp_path / "captured.json"

    fake_codex = fake_bin / "codex"
    fake_codex.write_text(
        f"""#!{sys.executable}
import json, os, sys
prompt = sys.stdin.read()
out = {{
    "argv": sys.argv[1:],
    "prompt_has_footer": "CNS_CHAIN_RECEIPT_PATH" in prompt,
    "gh_token_present": "GH_TOKEN" in os.environ,
    "receipt_env": os.environ.get("CNS_CHAIN_RECEIPT_PATH"),
    "cwd": os.getcwd(),
}}
with open({str(capture_json)!r}, "w", encoding="utf-8") as fh:
    json.dump(out, fh)
print("fake codex ok")
print("```cns-followons\\n[]\\n```")
""",
        encoding="utf-8",
    )
    fake_codex.chmod(0o755)

    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("GH_TOKEN", "ghp_should_be_scrubbed")

    ingested_calls: list[dict[str, Any]] = []
    fake_fo_mod = types.ModuleType("cns_followon")

    def _fake_ingest(**kwargs: Any) -> dict[str, Any]:
        ingested_calls.append(kwargs)
        return {"ok": True, "ingested": 1}

    fake_fo_mod.ingest_untrusted_runner_followons = _fake_ingest  # type: ignore[attr-defined]
    fake_fo_mod.list_followons = lambda *_a, **_kw: []  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "cns_followon", fake_fo_mod)

    m = _make_manifest(
        "fakecli",
        streams=[
            {
                "id": "s1",
                "depends_on": [],
                "adapter": "codex",
                "owns_paths": ["src/"],
                "timeout_seconds": 30,
                "prompt": "Implement feature X",
            }
        ],
    )
    plan = cns_chain.plan_chain(repo, m, save=True)
    cns_chain.approve_chain(repo, "fakecli", confirm_sha=plan["manifest_sha256"])

    # Create worktree via tick_chain state setup, then invoke run_stream_trampoline directly to verify lazy followon hook in-proc
    wt = cns_worktree.spawn_chain_worktree(repo, "fakecli", "s1")
    with cns_chain.chain_lock(repo):
        st = cns_chain._load_state_unlocked(repo, "fakecli")
        assert st is not None
        st["streams"]["s1"]["status"] = "launching"
        st["streams"]["s1"]["run_id"] = "run-fake1"
        st["streams"]["s1"]["worktree_path"] = wt["worktree"]
        st["streams"]["s1"]["branch"] = wt["branch"]
        cns_chain._save_state_unlocked(repo, "fakecli", st)

    rec = cns_chain.run_stream_trampoline(repo, chain_id="fakecli", stream_id="s1", run_id="run-fake1")
    assert rec["exit_code"] == 0
    assert rec["timed_out"] is False
    cap = json.loads(capture_json.read_text(encoding="utf-8"))
    assert cap["argv"] == ["exec", "-s", "workspace-write", "-"]
    assert cap["prompt_has_footer"] is True
    assert cap["gh_token_present"] is False
    assert cap["receipt_env"].endswith("s1.followons.json")
    assert len(ingested_calls) == 1
    assert ingested_calls[0]["source_chain"] == "fakecli"
    assert ingested_calls[0]["source_stream"] == "s1"


# ---------------------------------------------------------------------------
# 7. BLOCKED Halt, awaiting_decision Hold, and Timeout
# ---------------------------------------------------------------------------


def test_blocked_halt_and_awaiting_decision_hold(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_repo(tmp_path, "halt_repo")
    fake_bin = tmp_path / "halt_bin"
    fake_bin.mkdir()
    fail_cli = fake_bin / "opencode"
    fail_cli.write_text(f"#!{sys.executable}\nimport sys; sys.exit(2)\n", encoding="utf-8")
    fail_cli.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}")

    m = _make_manifest(
        "halt-demo",
        streams=[
            {
                "id": "s1",
                "depends_on": [],
                "emit_sentinel_slug": "halt-s1",
                "adapter": "opencode",
                "owns_paths": ["a/"],
                "timeout_seconds": 15,
                "prompt": "Fail cleanly",
            },
            {
                "id": "s2",
                "depends_on": ["s1"],
                "sentinel_slug": "halt-s1",
                "adapter": "print_only",
                "owns_paths": ["b/"],
                "timeout_seconds": 15,
                "prompt": "Should never launch",
            },
        ],
    )
    plan = cns_chain.plan_chain(repo, m, save=True)
    res = cns_chain.start_chain(
        repo,
        "halt-demo",
        approve_sha=plan["manifest_sha256"],
        watch=True,
        interval_seconds=0.08,
        max_ticks=60,
    )
    assert res["status"] == "halted_blocked"
    assert res["state"]["streams"]["s1"]["status"] == "blocked"
    assert res["state"]["streams"]["s2"]["worktree_path"] is None
    assert cns_sentinel.check_sentinel(repo, "halt-s1")["status"] == "BLOCKED"

    # awaiting_decision hold -> unblocks once resolved
    open_decisions = [
        {"id": "FO-1", "kind": "decision", "status": "open", "unblocks_chain": "dec-demo", "unblocks_stream": "s1"}
    ]
    fake_fo = types.ModuleType("cns_followon")
    fake_fo.list_followons = lambda *_a, **_kw: open_decisions  # type: ignore[attr-defined]
    fake_fo.ingest_untrusted_runner_followons = lambda **_kw: {"ingested": 0}  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "cns_followon", fake_fo)

    dec_m = _make_manifest("dec-demo")
    dec_plan = cns_chain.plan_chain(repo, dec_m, save=True)
    cns_chain.approve_chain(repo, "dec-demo", confirm_sha=dec_plan["manifest_sha256"])

    t1 = cns_chain.tick_chain(repo, chain_id="dec-demo")
    assert t1["status"] == "awaiting_decision"
    assert t1["launched"] == []

    # Resolve decision -> next tick launches and finishes!
    open_decisions.clear()
    t2 = cns_chain.watch_chain(repo, "dec-demo", interval_seconds=0.08, max_ticks=60)
    assert t2["status"] == "completed"


def test_trampoline_timeout_enforced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_repo(tmp_path, "timeout_repo")
    fake_bin = tmp_path / "to_bin"
    fake_bin.mkdir()
    slow_cli = fake_bin / "opencode"
    slow_cli.write_text(f"#!{sys.executable}\nimport time; time.sleep(30)\n", encoding="utf-8")
    slow_cli.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}")

    m = _make_manifest(
        "to-demo",
        worktree_mode="none",
        streams=[
            {
                "id": "s1",
                "depends_on": [],
                "adapter": "opencode",
                "owns_paths": ["src/"],
                "timeout_seconds": 1.0,
                "prompt": "Sleep too long",
            }
        ],
    )
    plan = cns_chain.plan_chain(repo, m, save=True)
    cns_chain.approve_chain(repo, "to-demo", confirm_sha=plan["manifest_sha256"])
    with cns_chain.chain_lock(repo):
        st_to = cns_chain._load_state_unlocked(repo, "to-demo")
        assert st_to is not None
        st_to["streams"]["s1"]["status"] = "launching"
        st_to["streams"]["s1"]["run_id"] = "run-to1"
        cns_chain._save_state_unlocked(repo, "to-demo", st_to)
    rec = cns_chain.run_stream_trampoline(repo, chain_id="to-demo", stream_id="s1", run_id="run-to1")
    assert rec["timed_out"] is True
    assert rec["exit_code"] == 124


# ---------------------------------------------------------------------------
# 8. <= 5s Cancel, Global Kill-Switch PGID Termination & PID-Reuse Immunity
# ---------------------------------------------------------------------------


@pytest.mark.skipif(os.name == "nt", reason="POSIX PGID and SIGTERM/SIGKILL signals")
def test_cancel_and_kill_switch_terminate_stubborn_pgids_and_pidlock_reuse_immunity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "kill_repo")
    fake_bin = tmp_path / "kill_bin"
    fake_bin.mkdir()
    ready_dir = tmp_path / "stubborn_ready"
    ready_dir.mkdir()
    stubborn_cli = fake_bin / "opencode"
    stubborn_cli.write_text(
        f"#!{sys.executable}\n"
        "import os, pathlib, signal, time\n"
        "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        "cid = os.environ.get('CNS_CHAIN_ID', 'unknown')\n"
        f"pathlib.Path({str(ready_dir)!r}, f'{{cid}}.ready').write_text('ready', encoding='utf-8')\n"
        "while True:\n"
        "    time.sleep(0.5)\n",
        encoding="utf-8",
    )
    stubborn_cli.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}")

    # 1. cancel_chain terminates active trampoline PGID in <= 5s
    m1 = _make_manifest(
        "cancel-demo",
        streams=[
            {
                "id": "s1",
                "depends_on": [],
                "adapter": "opencode",
                "owns_paths": ["src/"],
                "timeout_seconds": 60,
                "prompt": "Stubborn sleep",
            }
        ],
    )
    p1 = cns_chain.plan_chain(repo, m1, save=True)
    start1 = cns_chain.start_chain(repo, "cancel-demo", approve_sha=p1["manifest_sha256"], watch=False)
    pid1 = start1["launched"][0]["pid"]

    # Wait until trampoline holds .pidlock AND stubborn child has installed SIG_IGN (no pre-launch race)
    deadline = time.monotonic() + 12.0
    active1: list[dict[str, Any]] = []
    ready1 = ready_dir / "cancel-demo.ready"
    while time.monotonic() < deadline:
        active1 = cns_chain.collect_active_chain_pgids(repo)
        if active1 and active1[0]["pidlock_held"] and ready1.is_file():
            break
        time.sleep(0.03)
    assert active1 and active1[0]["pidlock_held"] is True and ready1.is_file()

    t0 = time.monotonic()
    cres = cns_chain.cancel_chain(repo, "cancel-demo", reason="User abort", grace_seconds=0.3)
    assert time.monotonic() - t0 < 5.0
    assert cres["status"] == "cancelled"
    assert (len(cres["terminated"]) + len(cres["escalated_sigkill"])) >= 1
    assert _wait_for_pid_exit(pid1, timeout=3.0)

    # 2. Global cns_board.trigger_kill_switch kills active chain PGID lock-free in <= 5s
    m2 = _make_manifest(
        "ks-demo",
        streams=[
            {
                "id": "s1",
                "depends_on": [],
                "adapter": "opencode",
                "owns_paths": ["src2/"],
                "timeout_seconds": 60,
                "prompt": "Stubborn sleep 2",
            }
        ],
    )
    p2 = cns_chain.plan_chain(repo, m2, save=True)
    start2 = cns_chain.start_chain(repo, "ks-demo", approve_sha=p2["manifest_sha256"], watch=False)
    pid2 = start2["launched"][0]["pid"]

    deadline = time.monotonic() + 12.0
    act2: list[dict[str, Any]] = []
    ready2 = ready_dir / "ks-demo.ready"
    while time.monotonic() < deadline:
        act2 = [a for a in cns_chain.collect_active_chain_pgids(repo) if a["chain_id"] == "ks-demo"]
        if act2 and act2[0]["pidlock_held"] and ready2.is_file():
            break
        time.sleep(0.03)
    assert act2 and act2[0]["pidlock_held"] is True and ready2.is_file()

    t0 = time.monotonic()
    ks = cns_board.trigger_kill_switch(repo, actor="owner", reason="Emergency stop", grace_seconds=0.3)
    assert time.monotonic() - t0 < 5.0
    assert ks["active"] is True
    assert ks["board_paused"] is True
    all_killed = ks["terminated"] + ks["escalated_sigkill"]
    assert any(item.get("source") == "cns_chain" and item.get("chain_id") == "ks-demo" for item in all_killed)
    assert _wait_for_pid_exit(pid2, timeout=3.0)

    # 3. PID-reuse immunity: an unrelated live process whose .pidlock is NOT held MUST NEVER be killed!
    cns_board.clear_kill_switch(repo, actor="owner", reason="Reset")
    cns_board.resume_board(repo, message="Resume", by="owner")
    unrelated = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        start_new_session=True,
    )
    try:
        unrel_pid = unrelated.pid
        unrel_pgid = os.getpgid(unrel_pid)
        stale_lock = repo / ".cns-local" / "chains" / "locks" / "reuse-demo_s1_run-stale.pidlock"
        stale_lock.parent.mkdir(parents=True, exist_ok=True)
        stale_lock.write_text("stale\n", encoding="utf-8")
        stale_state = {
            "schema_version": 1,
            "chain_id": "reuse-demo",
            "status": "running",
            "visibility": "public",
            "streams": {
                "s1": {
                    "id": "s1",
                    "status": "running",
                    "run_id": "run-stale",
                    "pid": unrel_pid,
                    "pgid": unrel_pgid,
                    "host": cns_chain._local_host(),
                    "pidlock_path": str(stale_lock),
                }
            },
        }
        (repo / ".cns-local" / "chains" / "reuse-demo.state.json").write_text(
            json.dumps(stale_state), encoding="utf-8"
        )

        # Both cancel_chain and trigger_kill_switch MUST skip because pidlock is NOT held
        ks2 = cns_board.trigger_kill_switch(repo, actor="owner", reason="Check PID reuse", grace_seconds=0.2)
        assert any(
            it.get("chain_id") == "reuse-demo" and it.get("reason") == "pidlock_not_held"
            for it in ks2["skipped_unmanaged"]
        )
        assert unrelated.poll() is None

        cres2 = cns_chain.cancel_chain(repo, "reuse-demo", grace_seconds=0.2)
        assert any(it.get("reason") == "pidlock_not_held" for it in cres2["skipped"])
        assert unrelated.poll() is None
    finally:
        unrelated.kill()
        unrelated.wait(timeout=3)


# ---------------------------------------------------------------------------
# 9. cns_service.py "chain" Periodic Service & Overwrite Warning
# ---------------------------------------------------------------------------


def test_cns_service_chain_config_and_cross_repo_warning(tmp_path: Path) -> None:
    assert "chain" not in cns_service.DEFAULT_ONBOARD_SERVICES
    assert "chain" in cns_service.VALID_SERVICES
    assert "chain" in cns_service.PERIODIC_SERVICES

    repo_a = _init_repo(tmp_path, "svc_repo_a")
    repo_b = _init_repo(tmp_path, "svc_repo_b")
    (repo_a / "cns").mkdir()
    (repo_a / "cns" / "epic.py").write_text("# stub\n", encoding="utf-8")
    (repo_b / "cns").mkdir()
    (repo_b / "cns" / "epic.py").write_text("# stub\n", encoding="utf-8")

    mac = cns_service.render_service_configs(repo_a, os_name="macos", services=("chain",), interval_seconds=30, target_dir=tmp_path / "la")
    plist_obj = plistlib.loads(mac["services"][0]["content"].encode("utf-8"))
    assert plist_obj["Label"] == "ai.swarmcns.chain"
    assert plist_obj["AbandonProcessGroup"] is True
    assert plist_obj["KeepAlive"] is False
    assert plist_obj["StartInterval"] == 30
    assert plist_obj["ProgramArguments"][-4:] == ["chain", "tick", "--all", "--json"]

    lin = cns_service.render_service_configs(repo_a, os_name="linux", services=("chain",), interval_seconds=30, target_dir=tmp_path / "sd")
    assert "KillMode=process" in lin["services"][0]["content"]
    assert "Type=oneshot" in lin["services"][0]["content"]
    assert len(lin["services"][0]["extra_files"]) == 1
    assert "Persistent=true" in lin["services"][0]["extra_files"][0]["content"]

    win = cns_service.render_service_configs(repo_a, os_name="windows", services=("chain",), interval_seconds=60, target_dir=tmp_path / "win")
    el = ET.fromstring(win["services"][0]["content"].encode("utf-8"))
    assert el.tag.endswith("Task")
    assert "<RunLevel>LeastPrivilege</RunLevel>" in win["services"][0]["content"]

    # Overwriting existing chain service targeting different CNS_REPO_ROOT emits warning
    la_dir = tmp_path / "la_inst"
    cns_service.install_services(repo_a, os_name="macos", services=("chain",), target_dir=la_dir, activate=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        inst_b = cns_service.install_services(repo_b, os_name="macos", services=("chain",), target_dir=la_dir, activate=False)
    assert inst_b["warnings"]
    assert "CNS_REPO_ROOT" in inst_b["warnings"][0]
    assert any("CNS_REPO_ROOT" in str(w.message) for w in caught)

    # setup_chain_service warns on mode: chats manifests
    chat_m = _make_manifest("chat-demo", mode="chats")
    cns_chain.plan_chain(repo_a, chat_m, save=True)
    setup_res = cns_chain.setup_chain_service(repo_a, os_name="macos", target_dir=la_dir, dry_run=True)
    assert any("mode='chats'" in w for w in setup_res["warnings"])


# ---------------------------------------------------------------------------
# 10. Private Chain Board Redaction & Opt-In mode: chats Fallback
# ---------------------------------------------------------------------------


def test_private_chain_board_redaction_and_chats_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "priv_board_repo")
    priv_m = _make_manifest(
        "secret-commercial-launch",
        visibility="local_private",
        mode="notify_only",
        streams=[
            {
                "id": "secret-stream-1",
                "title": "Top Secret Pricing Launch",
                "depends_on": [],
                "adapter": "notify_only",
                "owns_paths": ["internal/private/pricing.md"],
                "timeout_seconds": 60,
                "prompt": "Confidential prompt text that must never hit messages.jsonl",
            }
        ],
    )
    plan = cns_chain.plan_chain(repo, priv_m, save=True)
    res = cns_chain.start_chain(repo, "secret-commercial-launch", approve_sha=plan["manifest_sha256"])
    assert res["launched"][0]["status"] == "ready_for_handoff"

    msgs_file = repo / ".cns-board" / "messages.jsonl"
    assert msgs_file.is_file()
    raw_board = msgs_file.read_text(encoding="utf-8")
    assert "secret-commercial-launch" not in raw_board
    assert "secret-stream-1" not in raw_board
    assert "Confidential prompt text" not in raw_board
    assert "local_private" in raw_board

    # status exclude_private hides private chains
    pub_status = cns_chain.get_chain_status(repo, exclude_private=True)
    assert pub_status["count"] == 0
    all_status = cns_chain.get_chain_status(repo, exclude_private=False)
    assert all_status["count"] == 1

    # Opt-in mode: chats without loopback env falls back cleanly to notify_only
    for k in ("ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_CONVERSATION_ID"):
        monkeypatch.delenv(k, raising=False)
    chats_m = _make_manifest("chats-fallback-demo", mode="chats")
    cplan = cns_chain.plan_chain(repo, chats_m, save=True)
    assert any("mode='chats'" in w for w in cplan["warnings"])
    cres = cns_chain.start_chain(repo, "chats-fallback-demo", approve_sha=cplan["manifest_sha256"])
    assert cres["launched"][0]["mode"] == "chats_fallback_notify_only"
    assert cres["launched"][0]["status"] == "ready_for_handoff"


def test_gate2_trampoline_cancel_guard_stale_receipt_grace_chats_and_private_draft_sentinel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "gate2_chain_repo")
    m = _make_manifest("g2-chain", worktree_mode="none")
    plan = cns_chain.plan_chain(repo, m, save=True)

    # P2-2(a): draft manifest saved with 0o600 permissions
    draft_path = Path(plan["draft_path"])
    if os.name != "nt":
        assert stat.S_IMODE(draft_path.stat().st_mode) == 0o600

    cns_chain.approve_chain(repo, "g2-chain", confirm_sha=plan["manifest_sha256"])

    # P1-4: trampoline refuses launch when status != launching, run_id mismatches, chain cancelled, or kill switch active
    with pytest.raises(cns_chain.ChainExecutionError, match="expected status='launching'"):
        cns_chain.run_stream_trampoline(repo, chain_id="g2-chain", stream_id="s1", run_id="run-a")

    with cns_chain.chain_lock(repo):
        st = cns_chain._load_state_unlocked(repo, "g2-chain")
        assert st is not None
        st["streams"]["s1"]["status"] = "launching"
        st["streams"]["s1"]["run_id"] = "run-expected"
        cns_chain._save_state_unlocked(repo, "g2-chain", st)

    with pytest.raises(cns_chain.ChainExecutionError, match="run_id"):
        cns_chain.run_stream_trampoline(repo, chain_id="g2-chain", stream_id="s1", run_id="run-wrong")

    cns_board.trigger_kill_switch(repo, actor="owner", reason="test trampoline abort")
    try:
        with pytest.raises(cns_chain.ChainExecutionError, match="kill switch"):
            cns_chain.run_stream_trampoline(repo, chain_id="g2-chain", stream_id="s1", run_id="run-expected")
    finally:
        cns_board.clear_kill_switch(repo, actor="owner", unpause_board=True)

    cns_chain.cancel_chain(repo, "g2-chain", reason="cancelled before trampoline", actor="owner")
    with pytest.raises(cns_chain.ChainExecutionError, match="cancelled"):
        cns_chain.run_stream_trampoline(repo, chain_id="g2-chain", stream_id="s1", run_id="run-expected")

    # P1-5(a)+(b): stale epoch-1 exit receipt is ignored on epoch-2 AND launching with pid=None within 30s grace stays launching
    m2 = _make_manifest("g2-reconcile", worktree_mode="none")
    p2 = cns_chain.plan_chain(repo, m2, save=True)
    cns_chain.approve_chain(repo, "g2-reconcile", confirm_sha=p2["manifest_sha256"])
    dirs = cns_chain._resolve_chain_dirs(repo)
    stale_rcpt = cns_chain._exit_receipt_path(dirs, "g2-reconcile", "s1")
    stale_rcpt.parent.mkdir(parents=True, exist_ok=True)
    stale_rcpt.write_text(
        json.dumps({"chain_id": "g2-reconcile", "stream_id": "s1", "run_id": "run-epoch-1", "exit_code": 0}),
        encoding="utf-8",
    )
    with cns_chain.chain_lock(repo):
        st2 = cns_chain._load_state_unlocked(repo, "g2-reconcile")
        assert st2 is not None
        st2["status"] = "running"
        st2["streams"]["s1"]["status"] = "launching"
        st2["streams"]["s1"]["run_id"] = "run-epoch-2"
        st2["streams"]["s1"]["pid"] = None
        st2["streams"]["s1"]["started_at"] = cns_chain._utc_iso()
        cns_chain._save_state_unlocked(repo, "g2-reconcile", st2)

    actions_grace = cns_chain._reconcile_running_streams(repo, "g2-reconcile", p2["manifest"])
    assert actions_grace == []
    st2_after = cns_chain.get_chain_status(repo, chain_id="g2-reconcile")["chains"][0]
    assert st2_after["streams"]["s1"]["status"] == "launching"

    # Once started_at is older than 30s grace with no matching receipt, it transitions cleanly to blocked
    with cns_chain.chain_lock(repo):
        st2 = cns_chain._load_state_unlocked(repo, "g2-reconcile")
        assert st2 is not None
        st2["streams"]["s1"]["started_at"] = "2020-01-01T00:00:00Z"
        cns_chain._save_state_unlocked(repo, "g2-reconcile", st2)
    actions_expired = cns_chain._reconcile_running_streams(repo, "g2-reconcile", p2["manifest"])
    assert len(actions_expired) == 1 and actions_expired[0]["type"] == "stream_blocked"

    # P1-5(c): mode="chats" running stream is NOT marked blocked on tick 2
    chats_m = _make_manifest("g2-chats-live", mode="chats", worktree_mode="none")
    cp = cns_chain.plan_chain(repo, chats_m, save=True)
    monkeypatch.setattr(
        cns_chain.cns_control_loops,
        "invoke_antigravity_conversation_service",
        lambda *_a, **_kw: {"ok": True, "conversation_id": "conv-123"},
    )
    res_chats = cns_chain.start_chain(repo, "g2-chats-live", approve_sha=cp["manifest_sha256"])
    assert res_chats["launched"][0]["status"] == "running"
    tick2 = cns_chain.tick_chain(repo, chain_id="g2-chats-live")
    assert tick2["state"]["streams"]["s1"]["status"] == "running"

    # P2-2(b): private chain sentinel redacts chain_id / stream_id / raw error_summary
    priv_m = _make_manifest(
        "secret-sentinel-chain",
        visibility="local_private",
        streams=[
            {
                "id": "secret-s1",
                "depends_on": [],
                "emit_sentinel_slug": "priv-emit-slug",
                "adapter": "print_only",
                "owns_paths": ["internal/private/foo.md"],
                "timeout_seconds": 30,
                "prompt": "Secret",
            }
        ],
    )
    priv_p = cns_chain.plan_chain(repo, priv_m, save=True)
    cns_chain._execute_post_reconcile_actions(
        repo,
        "secret-sentinel-chain",
        priv_p["manifest"],
        [{"type": "stream_blocked", "stream": priv_p["manifest"]["streams"][0], "run_id": "r1", "error_summary": "LEAK_SECRET_ERR"}],
    )
    sent = cns_sentinel.check_sentinel(repo, "priv-emit-slug")
    assert sent["status"] == "BLOCKED"
    assert "secret-sentinel-chain" not in str(sent)
    assert "secret-s1" not in str(sent)
    assert "LEAK_SECRET_ERR" not in str(sent)
