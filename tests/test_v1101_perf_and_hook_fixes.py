"""v1.10.1 hotfix regressions: privacy-scan scaling, non-blocking dashboard notice, fast ack, PreToolUse guard."""

from __future__ import annotations

import http.client
import importlib.util
import json
import os
import shutil
import site
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

_REAL_USER_SITE = site.getusersitepackages()

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_privacy  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402

GUARD_SCRIPT = ROOT / "plugins" / "antigravity-swarmcns" / "hooks" / "cns_card_guard.py"

# Generous wall-clock ceilings: the pre-fix code needed ~50s (privacy) / ~2min (notice)
# for 100 epics, so a ceiling of seconds still catches any O(N^2) regression.
FAST_SECONDS = 3.0
SYNTHETIC_EPICS = 40


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    if _REAL_USER_SITE and Path(_REAL_USER_SITE).is_dir():
        parts = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
        if _REAL_USER_SITE not in parts:
            monkeypatch.setenv("PYTHONPATH", os.pathsep.join([_REAL_USER_SITE, *parts]))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _many_epic_repo(tmp_path: Path, n_epics: int = SYNTHETIC_EPICS) -> Path:
    repo = tmp_path / "bigproj"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=True)
    src = repo / "specs" / "EPIC_000_CNS"
    for i in range(1, n_epics + 1):
        shutil.copytree(src, repo / "specs" / f"EPIC_{i:03d}_X{i % 10}{i // 10 % 10}")
    # Stale AGENTS.md makes the post-upgrade notice actionable (hygiene drift).
    (repo / "AGENTS.md").write_text("# EOS v0.4.0 Operating Contract\n", encoding="utf-8")
    return repo


# ---------------------------------------------------------------------------
# BUG-01a: check_privacy() scales linearly with epic count
# ---------------------------------------------------------------------------


def test_check_privacy_many_epics_is_fast_and_scope_does_not_leak(tmp_path: Path) -> None:
    repo = _many_epic_repo(tmp_path)
    assert cns_privacy._scan_cache() is None
    t0 = time.monotonic()
    report = cns_privacy.check_privacy(repo)
    elapsed = time.monotonic() - t0
    assert report["cards_checked"] >= SYNTHETIC_EPICS
    assert elapsed < FAST_SECONDS, f"check_privacy took {elapsed:.2f}s for {SYNTHETIC_EPICS} epics"
    # Memoization is scoped to a single audit pass and never outlives it.
    assert cns_privacy._scan_cache() is None


def test_repo_scan_scope_is_reentrant_and_memoizes_stream_paths(tmp_path: Path) -> None:
    raw = {"id": "s", "path": "specs/streamA"}
    root = tmp_path.resolve()
    (root / "specs").mkdir()
    with cns_privacy.repo_scan_scope():
        outer = cns_privacy._scan_cache()
        assert outer is not None
        first = cns_privacy._stream_paths(raw, root)
        with cns_privacy.repo_scan_scope():
            assert cns_privacy._scan_cache() is outer
            assert cns_privacy._stream_paths(raw, root) == first
        assert cns_privacy._scan_cache() is outer, "inner scope must not tear down the outer cache"
        assert len([k for k in outer if k[0] == "stream_paths"]) == 1
        # Callers may mutate the returned list without poisoning the cache.
        first.append("poison")
        assert "poison" not in cns_privacy._stream_paths(raw, root)
    assert cns_privacy._scan_cache() is None
    assert cns_privacy._stream_paths(raw, root) == ["specs/streamA"]


def test_priv06_result_unchanged_by_memoization(tmp_path: Path) -> None:
    repo = _many_epic_repo(tmp_path, n_epics=3)
    private_ep = repo / ".eos-local" / "streams" / "secret" / "EPIC_900_SEC"
    (private_ep / "_eos" / "work").mkdir(parents=True)
    (private_ep / "_eos" / "EPIC.md").write_text("---\nid: EPIC_900_SEC\nprivate: true\n---\n", encoding="utf-8")
    body = "See EPIC_900_SEC for details.\n"
    plain = cns_privacy.check_priv06_references(repo, body=body)
    with cns_privacy.repo_scan_scope():
        scoped_first = cns_privacy.check_priv06_references(repo, body=body)
        scoped_second = cns_privacy.check_priv06_references(repo, body=body)
    assert plain and plain == scoped_first == scoped_second


# ---------------------------------------------------------------------------
# BUG-01b: `site serve` GET / never blocks on the post-upgrade doctor scan
# ---------------------------------------------------------------------------


def _get_json(port: int, path: str) -> tuple[int, Any, float]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    t0 = time.monotonic()
    conn.request("GET", path)
    resp = conn.getresponse()
    raw = resp.read().decode("utf-8")
    elapsed = time.monotonic() - t0
    conn.close()
    return resp.status, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw), elapsed


def test_site_get_root_and_notice_endpoint_never_block_on_doctor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _many_epic_repo(tmp_path, n_epics=8)
    release = threading.Event()
    calls: list[str] = []
    real_check = cns_doctor.check_post_upgrade_notice

    def _slow_check(repo_root: Any, **kwargs: Any) -> Any:
        calls.append(str(repo_root))
        assert release.wait(timeout=30), "test never released the slow doctor scan"
        return real_check(repo_root, **kwargs)

    monkeypatch.setattr(cns_doctor, "check_post_upgrade_notice", _slow_check)

    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, epic_mod=epic_mod)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        status, body, elapsed = _get_json(port, "/")
        assert status == 200
        assert elapsed < FAST_SECONDS, f"GET / took {elapsed:.2f}s while doctor scan was stuck"
        assert calls == [], "GET / must not trigger the post-upgrade scan synchronously"

        status, snap, elapsed = _get_json(port, "/api/snapshot.json")
        assert status == 200
        assert elapsed < FAST_SECONDS
        assert snap["meta"]["post_upgrade_notice"] is None
        assert snap["meta"]["post_upgrade_notice_deferred"] is True

        status, pending, elapsed = _get_json(port, "/api/doctor/notice")
        assert status == 200
        assert elapsed < FAST_SECONDS
        assert pending["status"] == "pending"
        assert pending["notice"] is None

        # Polling while pending reuses the single in-flight scan (no thread pile-up).
        for _ in range(3):
            assert _get_json(port, "/api/doctor/notice")[1]["status"] == "pending"
        deadline = time.monotonic() + 5
        while not calls and time.monotonic() < deadline:
            time.sleep(0.02)
        assert len(calls) == 1

        release.set()
        deadline = time.monotonic() + 60
        ready: dict[str, Any] = {}
        while time.monotonic() < deadline:
            _status, ready, _elapsed = _get_json(port, "/api/doctor/notice")
            if ready["status"] != "pending":
                break
            time.sleep(0.1)
        assert ready["status"] == "ready", ready
        notice = ready["notice"]
        assert notice is not None
        assert notice["actionable_count"] >= 1
        assert {"installed_version", "categories", "banner_lines", "ack_command"} <= set(notice)
        assert "stale_repo_rules" in notice["categories"]
        assert len(calls) == 1, "completed notice must be served from cache"

        # Once acknowledged, the cheap watermark check answers immediately with no scan.
        cns_doctor.ack_doctor_version(repo)
        status, cleared, elapsed = _get_json(port, "/api/doctor/notice")
        assert status == 200
        assert cleared["status"] == "ready" and cleared["notice"] is None
        assert len(calls) == 1
    finally:
        release.set()
        server.shutdown()
        server.server_close()


def test_site_notice_endpoint_respects_host_guard(tmp_path: Path) -> None:
    repo = _many_epic_repo(tmp_path, n_epics=1)
    server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, epic_mod=epic_mod)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", "/api/doctor/notice", headers={"Host": "evil.example.com"})
        resp = conn.getresponse()
        resp.read()
        conn.close()
        assert resp.status in (400, 403), resp.status
    finally:
        server.shutdown()
        server.server_close()


def test_build_snapshot_stays_backward_compatible_for_direct_callers(tmp_path: Path) -> None:
    import streams as streams_mod

    repo = _many_epic_repo(tmp_path, n_epics=1)
    direct = streams_mod.collect_repo_snapshot(repo, lite=True)
    assert direct["meta"]["post_upgrade_notice"] is not None
    assert direct["meta"]["post_upgrade_notice_deferred"] is False
    deferred = streams_mod.collect_repo_snapshot(repo, lite=True, include_post_upgrade_notice=False)
    assert deferred["meta"]["post_upgrade_notice"] is None
    assert deferred["meta"]["post_upgrade_notice_deferred"] is True


# ---------------------------------------------------------------------------
# BUG-01c: `doctor --ack` only stamps the watermark
# ---------------------------------------------------------------------------


def test_doctor_ack_is_fast_and_skips_full_scan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _many_epic_repo(tmp_path)

    def _boom(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("doctor --ack must not run the full run_doctor() scan")

    monkeypatch.setattr(cns_doctor, "run_doctor", _boom)

    t0 = time.monotonic()
    rc = epic_mod.main(["doctor", "--ack", "--json", "--repo", str(repo)])
    elapsed = time.monotonic() - t0
    assert rc == 0
    assert elapsed < FAST_SECONDS, f"doctor --ack took {elapsed:.2f}s"
    out = json.loads(capsys.readouterr().out)
    assert out["fast_ack"] is True
    assert out["acknowledged"]["reason"] == "cli_ack"
    mark = repo / ".cns-local" / "last_seen_eos_version.json"
    assert mark.is_file()
    assert json.loads(mark.read_text(encoding="utf-8"))["seen_version"] == out["installed_version"]
    assert cns_doctor.check_post_upgrade_notice(repo) is None

    rc_text = epic_mod.main(["doctor", "--ack", "--repo", str(repo)])
    assert rc_text == 0
    assert "Acknowledged SwarmCNS v" in capsys.readouterr().out


def test_doctor_ack_with_fix_flags_still_runs_full_doctor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _many_epic_repo(tmp_path, n_epics=1)
    ran: list[bool] = []
    real_run = cns_doctor.run_doctor

    def _spy(*a: Any, **k: Any) -> Any:
        ran.append(True)
        return real_run(*a, **k)

    monkeypatch.setattr(cns_doctor, "run_doctor", _spy)
    rc = epic_mod.main(["doctor", "--ack", "--fix-gitignore", "--json", "--repo", str(repo)])
    assert rc in (0, 1)
    assert ran, "--fix-gitignore must keep the full doctor path"
    assert json.loads(capsys.readouterr().out)["acknowledged"]["reason"] == "cli_ack"


# ---------------------------------------------------------------------------
# BUG-02: Antigravity PreToolUse needs an explicit decision on allow
# ---------------------------------------------------------------------------


def _load_guard() -> Any:
    spec = importlib.util.spec_from_file_location("cns_card_guard_under_test", GUARD_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ag(name: str, args: dict[str, Any], cwd: str = "/workspace/myrepo") -> dict[str, Any]:
    return {"cwd": cwd, "toolCall": {"id": "t", "name": name, "args": args}}


def _cc(name: str, tool_input: dict[str, Any], cwd: str = "/workspace/myrepo") -> dict[str, Any]:
    return {"cwd": cwd, "tool_name": name, "tool_input": tool_input}


ALLOW_AG = {"decision": "allow"}


@pytest.mark.parametrize(
    "payload",
    [
        _ag("write_file", {"Path": "/workspace/myrepo/apps/web/src/foo.ts", "Content": "x"}),
        _ag("write_file", {"Path": "apps/web/src/foo.ts"}),
        _ag("write_to_file", {"TargetFile": "/workspace/myrepo/README.md"}),
        _ag("write_file", {"Path": "/tmp/scratch/specs/EPIC_001/_eos/work/S1-01.md"}, cwd="/tmp/scratch"),
        _ag("write_file", {"Path": "/workspace/myrepo/tests/fixtures/EPIC_001/_eos/work/S1-01.md"}),
        _ag("edit_file", {"Path": "/workspace/myrepo/specs/EPIC_001_APP/_eos/work/S1-05.md"}),
        _ag("replace_file_content", {"TargetFile": "/workspace/myrepo/specs/EPIC_001_APP/_eos/EPIC.md"}),
        _ag("run_command", {"CommandLine": "ls"}),
        _ag("write_file", {}),
        _ag("write_file", {"Path": ""}),
    ],
)
def test_guard_antigravity_allow_returns_explicit_decision(payload: dict[str, Any]) -> None:
    guard = _load_guard()
    assert guard.evaluate_hook_payload(payload) == ALLOW_AG
    assert guard.run_hook(json.dumps(payload)) == ALLOW_AG


@pytest.mark.parametrize(
    "path",
    [
        "/workspace/myrepo/specs/EPIC_001_APP/_eos/EPIC.md",
        "/workspace/myrepo/specs/EPIC_001_APP/_eos/work/S1-05.md",
        "specs/EPIC_001_APP/_eos/work/S1-05.md",
    ],
)
@pytest.mark.parametrize("tool", ["write_file", "write_to_file", "create_file"])
def test_guard_antigravity_deny_eos_cards_and_epics(tool: str, path: str) -> None:
    guard = _load_guard()
    res = guard.evaluate_hook_payload(_ag(tool, {"Path": path, "Content": "---"}))
    assert res["decision"] == "deny"
    assert set(res) == {"decision", "reason"}
    assert res["reason"]


@pytest.mark.parametrize(
    "payload",
    [
        _cc("Write", {"file_path": "/workspace/myrepo/apps/web/src/foo.ts"}),
        _cc("Write", {"file_path": "/tmp/scratch/specs/EPIC_001/_eos/work/S1-01.md"}, cwd="/tmp/scratch"),
        _cc("Write", {"file_path": "/workspace/myrepo/tests/fixtures/EPIC_001/_eos/EPIC.md"}),
        _cc("Edit", {"file_path": "/workspace/myrepo/specs/EPIC_001_APP/_eos/work/S1-05.md"}),
        _cc("Bash", {"command": "ls"}),
        _cc("Write", {}),
    ],
)
def test_guard_claude_cursor_allow_stays_empty_object(payload: dict[str, Any]) -> None:
    guard = _load_guard()
    assert guard.evaluate_hook_payload(payload) == {}


@pytest.mark.parametrize(
    "path",
    [
        "/workspace/myrepo/specs/EPIC_001_APP/_eos/EPIC.md",
        "/workspace/myrepo/specs/EPIC_001_APP/_eos/work/S1-09.md",
    ],
)
def test_guard_claude_cursor_deny_unchanged(path: str) -> None:
    guard = _load_guard()
    res = guard.evaluate_hook_payload(_cc("Write", {"file_path": path}))
    assert set(res) == {"hookSpecificOutput"}
    hso = res["hookSpecificOutput"]
    assert hso["hookEventName"] == "PreToolUse"
    assert hso["permissionDecision"] == "deny"
    assert hso["permissionDecisionReason"]


@pytest.mark.parametrize("raw", ["", "   ", "{broken", "[]", "null", '"str"', "42", "{}", '{"toolCall": 3}'])
def test_guard_malformed_or_unrecognized_input_fails_open_with_empty_object(raw: str) -> None:
    guard = _load_guard()
    assert guard.run_hook(raw) == {}
    proc = subprocess.run(
        [sys.executable, str(GUARD_SCRIPT)], input=raw, capture_output=True, text=True, check=False
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == {}


def test_guard_subprocess_antigravity_allow_and_deny_wire_format() -> None:
    def _run(payload: dict[str, Any]) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, str(GUARD_SCRIPT)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout)

    assert _run(_ag("write_file", {"Path": "/workspace/myrepo/apps/web/src/foo.ts"})) == ALLOW_AG
    denied = _run(_ag("write_file", {"Path": "/workspace/myrepo/specs/EPIC_001/_eos/work/S1-01.md"}))
    assert denied["decision"] == "deny"
