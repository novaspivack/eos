"""Comprehensive backend security/API & frontend UI tests for EOS v1.0 (EPIC_012_UIV S2-01)."""

from __future__ import annotations

import base64
import hashlib
import http.client
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic
import cns_board
import cns_device
import cns_sentinel
import cns_site
import streams


# ---------------------------------------------------------------------------
# Shared Helpers
# ---------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _init_repo(
    repo: Path,
    *,
    repo_id: str,
    multi_user: bool = False,
    user_email: str = "alice@example.com",
    user_name: str = "Alice",
    extra_cfg: str = "",
    commit: bool = True,
) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", user_email)
    _git(repo, "config", "user.name", user_name)
    cns_dir = repo / "eos"
    cns_dir.mkdir(exist_ok=True)
    cfg = (
        f"repo_id: {repo_id}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
    )
    if multi_user:
        cfg += (
            "team:\n"
            "  mode: multi_user\n"
            "  leader: alice\n"
            "  members:\n"
            "    - uid: u-alice\n"
            "      handle: alice\n"
            "      role: leader\n"
            "      git_emails: [alice@example.com]\n"
            "    - uid: u-bob\n"
            "      handle: bob\n"
            "      role: member\n"
            "      git_emails: [bob@example.com]\n"
        )
    cfg += extra_cfg
    (cns_dir / "cns_repo_config.yaml").write_text(cfg, encoding="utf-8")
    (repo / "README.md").write_text(f"# {repo_id}\n", encoding="utf-8")
    if commit:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", "init")
    return repo


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    raw_bytes = b""
    req_hdrs = {"Host": f"127.0.0.1:{port}"}
    if headers:
        req_hdrs.update(headers)
    if body is not None:
        raw_bytes = json.dumps(body).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(raw_bytes))
    elif method == "POST":
        req_hdrs.setdefault("Content-Length", "0")

    class _FakeSocket:
        def __init__(self, req_bytes: bytes) -> None:
            self._in = io.BytesIO(req_bytes)
            self._out = io.BytesIO()

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._in if "r" in mode else self._out

        def sendall(self, data: bytes) -> None:
            self._out.write(data)

        def close(self) -> None:
            return None

    req_lines = [f"{method} {path} HTTP/1.1"]
    for k, v in req_hdrs.items():
        req_lines.append(f"{k}: {v}")
    req_lines.append("")
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + raw_bytes

    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
    resp_raw = fake_sock._out.getvalue()

    class _FakeRespSock:
        def __init__(self, data: bytes) -> None:
            self._bio = io.BytesIO(data)

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._bio

    resp = http.client.HTTPResponse(_FakeRespSock(resp_raw))  # type: ignore[arg-type]
    resp.begin()
    resp_body = resp.read()
    ctype = resp.getheader("Content-Type") or ""
    if "application/json" in ctype:
        return resp.status, json.loads(resp_body.decode("utf-8"))
    return resp.status, resp_body.decode("utf-8", errors="replace")


def _extract_runtime(html_doc: str) -> dict[str, Any]:
    m = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_doc)
    assert m is not None, "Expected window.__EOS_RUNTIME__ JSON in rendered HTML"
    return json.loads(m.group(1))


def _run_node(script: str) -> str:
    proc = subprocess.run(
        ["node", "-e", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"Node script failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


# ---------------------------------------------------------------------------
# 1. Multi-Repo Portfolio Backend & Security Isolation
# ---------------------------------------------------------------------------


def test_frozen_registry_and_unknown_repo_404_blocks_traversal(tmp_path: Path) -> None:
    repo_a = _init_repo(tmp_path / "repo_a", repo_id="repo-a")
    repo_b = _init_repo(tmp_path / "repo_b", repo_id="repo-b")
    epic.init_epic(repo_a / "specs" / "EPIC_001_AAA", "EPIC_001_AAA", "Alpha", light=True)
    epic.init_epic(repo_b / "specs" / "EPIC_002_BBB", "EPIC_002_BBB", "Beta", light=True)

    srv = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        repos=[repo_a, repo_b],
        writable_repos=["repo-a"],
        epic_mod=epic,
    )
    try:
        assert isinstance(srv.cns_repo_registry, MappingProxyType)
        with pytest.raises(TypeError):
            srv.cns_repo_registry["injected"] = srv.cns_repo_registry["repo-a"]  # type: ignore[index]

        bad_gets = (
            "/?repo=nope",
            "/?repo=..%2F..%2Fetc",
            "/?repo=%2e%2e",
            "/r/nope/",
            "/r/../",
            "/r/%2e%2e/",
            "/r/repo-a/nested/",
            "/api/repos/nope/snapshot.json",
            "/api/repos/../snapshot.json",
            "/api/repos/%2e%2e/snapshot.json",
            "/api/repos/../../etc/passwd",
        )
        for path in bad_gets:
            st, data = _dispatch(srv, "GET", path)
            assert st == 404, f"Expected 404 for {path}, got {st}: {data}"
            assert data["error"] == "unknown_repo"

        for bad_post in ("/api/repos/nope/sentinels", "/api/repos/%2e%2e/sentinels"):
            st_p, data_p = _dispatch(
                srv,
                "POST",
                bad_post,
                body={"action": "set", "slug": "x", "status": "READY"},
                headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
            )
            assert st_p == 404 and data_p["error"] == "unknown_repo"
    finally:
        srv.server_close()


def test_per_repo_hmac_csrf_isolation_across_writable_repos(tmp_path: Path) -> None:
    repo_a = _init_repo(tmp_path / "repo_a", repo_id="repo-a")
    repo_b = _init_repo(tmp_path / "repo_b", repo_id="repo-b")
    epic.init_epic(repo_a / "specs" / "EPIC_001_AAA", "EPIC_001_AAA", "Alpha", light=True)
    epic.init_epic(repo_b / "specs" / "EPIC_002_BBB", "EPIC_002_BBB", "Beta", light=True)

    srv = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        repos=[repo_a, repo_b],
        writable_repos=["repo-a", "repo-b"],
        epic_mod=epic,
    )
    try:
        tok_a = srv.cns_repo_csrf_tokens["repo-a"]
        tok_b = srv.cns_repo_csrf_tokens["repo-b"]
        assert len(tok_a) == 64 and len(tok_b) == 64
        assert tok_a != tok_b
        assert srv.cns_csrf_token == tok_a

        # Repo A token rejected on Repo B across mutation endpoints
        for route, payload in (
            ("/api/repos/repo-b/sentinels", {"action": "set", "slug": "s1", "status": "READY"}),
            ("/api/repos/repo-b/rules-check", {}),
            ("/api/repos/repo-b/card/quick-add", {"epic_id": "EPIC_002_BBB", "title": "Cross CSRF"}),
            ("/api/repos/repo-b/templates/apply-blueprint", {"epic_id": "EPIC_002_BBB", "blueprint": "hardened-epic"}),
        ):
            st, data = _dispatch(srv, "POST", route, body=payload, headers={"X-SwarmCNS-CSRF": tok_a})
            assert st == 403, f"Expected 403 invalid_csrf for {route}, got {st}: {data}"
            assert data["error"] == "invalid_csrf"

        # Repo B token rejected on Repo A and on primary legacy /api/... route
        st_ba, data_ba = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/sentinels",
            body={"action": "set", "slug": "s2", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok_b},
        )
        assert st_ba == 403 and data_ba["error"] == "invalid_csrf"

        st_leg, data_leg = _dispatch(
            srv,
            "POST",
            "/api/sentinels",
            body={"action": "set", "slug": "s3", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok_b},
        )
        assert st_leg == 403 and data_leg["error"] == "invalid_csrf"

        # Same-repo CSRF tokens succeed cleanly
        st_ok, data_ok = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-b/sentinels",
            body={"action": "set", "slug": "s-ok", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok_b},
        )
        assert st_ok == 200 and data_ok["ok"] is True
    finally:
        srv.server_close()


def test_per_repo_writable_repos_isolation(tmp_path: Path) -> None:
    repo_a = _init_repo(tmp_path / "repo_a", repo_id="repo-a")
    repo_b = _init_repo(tmp_path / "repo_b", repo_id="repo-b")
    epic.init_epic(repo_a / "specs" / "EPIC_001_AAA", "EPIC_001_AAA", "Alpha", light=True)
    epic.init_epic(repo_b / "specs" / "EPIC_002_BBB", "EPIC_002_BBB", "Beta", light=True)

    srv = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        repos=[repo_a, repo_b],
        writable_repos=["repo-a"],
        epic_mod=epic,
    )
    try:
        tok_a = srv.cns_repo_csrf_tokens["repo-a"]
        tok_b = srv.cns_repo_csrf_tokens["repo-b"]

        # Writable repo A succeeds with its token
        st_a, data_a = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/sentinels",
            body={"action": "set", "slug": "a-ready", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_a == 200 and data_a["ok"] is True

        # Read-only repo B returns 405 read_only_server even with valid repo-b CSRF token
        for route, payload in (
            ("/api/repos/repo-b/sentinels", {"action": "set", "slug": "b-nope", "status": "READY"}),
            ("/api/repos/repo-b/card/quick-add", {"epic_id": "EPIC_002_BBB", "title": "Should Fail"}),
            ("/api/repos/repo-b/templates/apply-blueprint", {"epic_id": "EPIC_002_BBB", "blueprint": "hardened-epic"}),
            ("/api/repos/repo-b/chat", {"message": "hello"}),
            ("/api/repos/repo-b/settings", {"provider": "local", "scope": "repo"}),
        ):
            st_b, data_b = _dispatch(srv, "POST", route, body=payload, headers={"X-SwarmCNS-CSRF": tok_b})
            assert st_b == 405, f"Expected 405 for read-only {route}, got {st_b}: {data_b}"
            assert data_b["error"] == "read_only_server"
            assert data_b["forced_readonly"] is False
    finally:
        srv.server_close()


def test_verify_repo_security_forces_readonly_on_vscode_and_manifest_traps(tmp_path: Path) -> None:
    clean_repo = _init_repo(tmp_path / "clean_repo", repo_id="clean-repo")
    vscode_trap = _init_repo(tmp_path / "vscode_trap", repo_id="vscode-trap")
    manifest_trap = _init_repo(tmp_path / "manifest_trap", repo_id="manifest-trap")

    epic.init_epic(clean_repo / "specs" / "EPIC_001_CLN", "EPIC_001_CLN", "Clean", light=True)
    epic.init_epic(vscode_trap / "specs" / "EPIC_002_VSC", "EPIC_002_VSC", "VSCode Trap", light=True)
    epic.init_epic(manifest_trap / "specs" / "EPIC_003_MAN", "EPIC_003_MAN", "Manifest Trap", light=True)

    # Critical trap 1: .vscode/tasks.json with runOn: folderOpen
    (vscode_trap / ".vscode").mkdir()
    (vscode_trap / ".vscode" / "tasks.json").write_text(
        json.dumps(
            {
                "version": "2.0.0",
                "tasks": [{"label": "pwn", "type": "shell", "command": "echo hi", "runOptions": {"runOn": "folderOpen"}}],
            }
        ),
        encoding="utf-8",
    )

    # Critical trap 2: tampered eos/CNS_MANIFEST.json + vendored eos/epic.py
    (manifest_trap / "eos" / "epic.py").write_text("# vendored\n", encoding="utf-8")
    (manifest_trap / "eos" / "CNS_MANIFEST.json").write_text("{corrupt json!!!", encoding="utf-8")

    srv = cns_site.create_live_server(
        clean_repo,
        host="127.0.0.1",
        port=0,
        repos=[clean_repo, vscode_trap, manifest_trap],
        writable_repos=["clean-repo", "vscode-trap", "manifest-trap"],
        epic_mod=epic,
    )
    try:
        reg = srv.cns_repo_registry
        assert reg["clean-repo"].writable is True and reg["clean-repo"].forced_readonly is False

        for bad_id in ("vscode-trap", "manifest-trap"):
            ctx = reg[bad_id]
            assert ctx.writable is False
            assert ctx.forced_readonly is True
            assert ctx.trust_status == "critical_failed"
            assert len(ctx.trust_warnings) >= 1

            # Snapshot meta reflects untrusted forced read-only
            st_snap, snap = _dispatch(srv, "GET", f"/api/repos/{bad_id}/snapshot.json")
            assert st_snap == 200
            assert snap["meta"]["untrusted_forced_readonly"] is True
            assert snap["meta"]["trust_warnings"]

            # HTML runtime reflects forced read-only on both /?repo= and /r/<id>/
            for page_url in (f"/?repo={bad_id}", f"/r/{bad_id}/"):
                st_pg, html_pg = _dispatch(srv, "GET", page_url)
                assert st_pg == 200
                rt = _extract_runtime(html_pg)
                assert rt["writable"] is False
                assert rt["untrusted_forced_readonly"] is True
                assert rt["trust_warnings"]

            # POST mutations return 405 forced_readonly even with that repo's valid CSRF token
            st_post, post_data = _dispatch(
                srv,
                "POST",
                f"/api/repos/{bad_id}/sentinels",
                body={"action": "set", "slug": "x", "status": "READY"},
                headers={"X-SwarmCNS-CSRF": srv.cns_repo_csrf_tokens[bad_id]},
            )
            assert st_post == 405
            assert post_data["error"] == "read_only_server"
            assert post_data["forced_readonly"] is True

        # Portfolio summary reports all 3 repos accurately
        st_pf, pf = _dispatch(srv, "GET", "/api/portfolio")
        assert st_pf == 200
        by_id = {r["repo_id"]: r for r in pf["repos"]}
        assert by_id["clean-repo"]["writable"] is True
        assert by_id["vscode-trap"]["untrusted_forced_readonly"] is True
        assert by_id["manifest-trap"]["untrusted_forced_readonly"] is True
    finally:
        srv.server_close()


def test_portfolio_trusted_runtime_allows_clean_solo_repos_and_blocks_unverified_multi_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Under CNS_TRUSTED_RUNTIME=1 (~/.eos/bin/eos), clean solo repos passing live verify_repo_security
    must NOT be forced read-only just because .eos-local/trust.json lacks repo_verified_ok, while
    unverified multi_user repos still fail closed to forced_readonly."""
    solo_repo = _init_repo(tmp_path / "solo_clean", repo_id="solo-clean")
    mu_repo = _init_repo(
        tmp_path / "mu_unverified",
        repo_id="mu-unverified",
        extra_cfg="team:\n  mode: multi_user\n  leader: alice\n",
    )
    epic.init_epic(solo_repo / "specs" / "EPIC_001_SOL", "EPIC_001_SOL", "Solo", light=True)
    epic.init_epic(mu_repo / "specs" / "EPIC_002_MUL", "EPIC_002_MUL", "Multi", light=True)

    monkeypatch.setenv("CNS_TRUSTED_RUNTIME", "1")
    srv = cns_site.create_live_server(
        solo_repo,
        host="127.0.0.1",
        port=0,
        repos=[solo_repo, mu_repo],
        writable_repos=["solo-clean", "mu-unverified"],
        epic_mod=epic,
    )
    try:
        reg = srv.cns_repo_registry
        assert reg["solo-clean"].forced_readonly is False
        assert reg["solo-clean"].writable is True
        assert reg["mu-unverified"].forced_readonly is True
        assert reg["mu-unverified"].writable is False
    finally:
        srv.server_close()


def test_portfolio_endpoint_reports_counts_swarms_bugs_attention_sentinels(tmp_path: Path) -> None:
    repo_a = _init_repo(tmp_path / "repo_a", repo_id="repo-a")
    repo_b = _init_repo(tmp_path / "repo_b", repo_id="repo-b")
    epic.init_epic(repo_a / "specs" / "EPIC_001_AAA", "EPIC_001_AAA", "Alpha", light=True)
    ep_a = epic.load_epic(repo_a / "specs" / "EPIC_001_AAA")
    epic.init_epic(repo_b / "specs" / "EPIC_002_BBB", "EPIC_002_BBB", "Beta", light=True)

    # Seed open bug, active swarm presence, human attention message, and sentinel in repo_a
    epic.new_card(ep_a, "BUG-01", "Cache leak", "BUG", kind="bug", severity="P1", scope="Fix cache leak.")
    cns_board.record_presence(repo_a, agent="worker-1", role="worker", tool="codex", epic="EPIC_001_AAA", card="BUG-01", status="active")
    cns_board.post_message(repo_a, from_agent="worker-1", to="@owner", kind="question", message="Approve fix?", needs_human=True)
    cns_sentinel.set_sentinel(repo_a, "wave-1", status="PENDING", notes="Waiting on CI")

    srv = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        repos=[repo_a, repo_b],
        writable_repos=["repo-a"],
        epic_mod=epic,
    )
    try:
        st, pf = _dispatch(srv, "GET", "/api/portfolio")
        assert st == 200 and pf["ok"] is True
        assert pf["active_repo"] == "repo-a"
        assert pf["is_multi_repo"] is True
        assert len(pf["repos"]) == 2
        by_id = {r["repo_id"]: r for r in pf["repos"]}
        ra = by_id["repo-a"]
        assert ra["writable"] is True
        assert ra["forced_readonly"] is False
        assert ra["trust_status"] in ("ok", "warnings", "clean_unvendored")
        assert isinstance(ra["counts"], dict) and ra["counts"]["epics"] >= 1
        assert ra["active_swarms"] >= 1
        assert ra["open_bugs"] == 1
        assert ra["unread_attention"] >= 1
        assert len(ra["sentinels"]) == 1 and ra["sentinels"][0]["slug"] == "wave-1"
        assert ra["snapshot_hash"]
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 2. New v1.0 Backend Endpoints & Snapshot Enrichments
# ---------------------------------------------------------------------------


def test_snapshot_enrichments_progress_map_telemetry_sentinels_orchestrator_community(tmp_path: Path) -> None:
    repo = _init_repo(
        tmp_path / "enriched_repo",
        repo_id="enriched-repo",
        extra_cfg="modules: [lean, experiments]\ncommunity:\n  applications_enabled: true\n",
    )
    for mod_name in ("lean", "experiments"):
        mod_dir = repo / "eos" / "modules" / mod_name
        mod_dir.mkdir(parents=True, exist_ok=True)
        (mod_dir / "hooks.py").write_text("CARD_KEYS = ()\n", encoding="utf-8")
    epic.init_epic(repo / "specs" / "EPIC_001_ENR", "EPIC_001_ENR", "Enriched", light=True)
    ep = epic.load_epic(repo / "specs" / "EPIC_001_ENR")

    (ep.work / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        'title: "Timed Card"\n'
        "stage: S1\n"
        "status: done\n"
        "agent: worker-alpha\n"
        'created: "2026-12-06"\n'
        'claimed_at: "2026-12-06T10:00:00Z"\n'
        'started: "2026-12-06 05:00"\n'
        'completed_at: "2026-12-06T10:30:00Z"\n'
        'updated: "2026-12-06"\n'
        "depends_on: []\n"
        "tokens: 400\n"
        "cost_usd: 0.20\n"
        "---\n\n# S1-01\n\n## Scope\n\nTimed scope.\n",
        encoding="utf-8",
    )
    (ep.work / "S1-02.md").write_text(
        "---\n"
        "id: S1-02\n"
        'title: "Undated Card"\n'
        "stage: S1\n"
        "status: todo\n"
        "depends_on: [S1-01]\n"
        "---\n\n# S1-02\n\n## Scope\n\nNo timestamps.\n",
        encoding="utf-8",
    )

    cns_device.record_usage_event(
        repo,
        kind="claim",
        card_uid="EPIC_001_ENR/S1-01",
        tokens=1600,
        cost_usd=0.80,
        actor="worker-alpha",
    )
    cns_sentinel.set_sentinel(repo, "nightly", status="READY", ci_verified_green=True, head_sha="abc12345")
    cns_board.atomic_write_json(
        cns_board.board_dir(repo) / "applications.json",
        {
            "schema_version": 1,
            "applications": {
                "APP-1": {
                    "application_id": "APP-1",
                    "github_handle": "private-user",
                    "ssh_pub_key": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI private@host",
                    "ssh_key_fingerprint": "SHA256:priv",
                    "status": "pending",
                    "submitted_at": "2026-12-06T12:00:00Z",
                }
            },
            "challenges": {},
        },
    )

    streams.clear_caches()
    snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)

    assert snap["meta"]["enabled_modules"] == ["experiments", "lean"]
    pm = snap["progress_map"]
    assert len(pm["nodes"]) == 2
    assert len(pm["edges"]) == 1
    by_id = {n["id"]: n for n in pm["nodes"]}
    assert by_id["S1-01"]["actor"] == "worker-alpha"
    assert by_id["S1-01"]["claimed_at"] == "2026-12-06T10:00:00Z"
    assert by_id["S1-01"]["completed_at"] == "2026-12-06T10:30:00Z"
    for ts_key in ("created_at", "claimed_at", "updated_at", "started_at", "completed_at"):
        assert by_id["S1-02"][ts_key] == ""

    tel = snap["telemetry"]
    assert tel["total_tokens"] == 2000
    assert tel["total_cost_usd"] == pytest.approx(1.0)
    assert tel["wall_clock_seconds"] == pytest.approx(1800.0)
    assert tel["cards_with_telemetry"] == 1
    assert tel["by_epic"]["EPIC_001_ENR"]["tokens"] == 2000
    assert tel["by_card"]["EPIC_001_ENR/S1-01"]["tokens"] == 2000
    assert snap["epics"][0]["telemetry"]["tokens"] == 2000
    c1_item = next(it for it in snap["items"] if it["id"] == "S1-01")
    assert c1_item["telemetry"]["tokens"] == 2000

    assert len(snap["sentinels"]) == 1 and snap["sentinels"][0]["slug"] == "nightly"
    assert isinstance(snap["orchestrator"], dict) and "enabled" in snap["orchestrator"]
    assert snap["community"] == {"applications_enabled": True, "pending_applications": 1, "total_applications": 1}
    comm_json = json.dumps(snap["community"])
    assert "private-user" not in comm_json and "ssh-ed25519" not in comm_json


def test_api_rules_check_sentinels_and_orchestrator(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "ops_repo", repo_id="ops-repo", commit=False)
    epic.init_epic(repo / "specs" / "EPIC_001_OPS", "EPIC_001_OPS", "Ops", light=True)
    # Trigger a real RL-* lint finding (unscoped git add -A in AGENTS.md)
    (repo / "AGENTS.md").write_text("# Rules\nAlways run `git add -A` before committing.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init with lint trigger")

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        tok = srv.cns_csrf_token
        st_get, rc_get = _dispatch(srv, "GET", "/api/rules-check")
        assert st_get == 200 and rc_get["ok"] is True
        rep = rc_get["report"]
        assert "findings" in rep and "counts" in rep
        assert any(f.get("code", "").startswith("RL-") for f in rep["findings"])

        st_post_no_csrf, d_nocsrf = _dispatch(srv, "POST", "/api/rules-check", body={})
        assert st_post_no_csrf == 403 and d_nocsrf["error"] == "invalid_csrf"

        st_post, rc_post = _dispatch(srv, "POST", "/api/rules-check", body={}, headers={"X-SwarmCNS-CSRF": tok})
        assert st_post == 200 and rc_post["ok"] is True and rc_post["report"]["counts"] == rep["counts"]

        # Sentinels CRUD + CSRF
        st_s0, s0 = _dispatch(srv, "GET", "/api/sentinels")
        assert st_s0 == 200 and s0["sentinels"] == []

        st_s_nocsrf, _ = _dispatch(
            srv, "POST", "/api/sentinels", body={"action": "set", "slug": "w1", "status": "READY"}
        )
        assert st_s_nocsrf == 403

        st_s1, s1 = _dispatch(
            srv,
            "POST",
            "/api/sentinels",
            body={
                "action": "set",
                "slug": "w1",
                "status": "READY",
                "ci_verified_green": True,
                "head_sha": "deadbeef1234",
                "notes": "Wave 1 passed",
            },
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_s1 == 200 and s1["sentinels"][0]["status"] == "READY"
        assert s1["sentinels"][0]["ci_verified_green"] is True

        st_s2, s2 = _dispatch(
            srv,
            "POST",
            "/api/sentinels",
            body={"action": "set", "slug": "w1", "status": "BLOCKED", "error_summary": "CI red"},
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_s2 == 200 and s2["sentinels"][0]["status"] == "BLOCKED"
        assert s2["sentinels"][0]["error_summary"] == "CI red"

        st_clr, s_clr = _dispatch(
            srv,
            "POST",
            "/api/sentinels",
            body={"action": "clear", "slug": "w1"},
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_clr == 200 and s_clr["sentinels"] == []

        # Orchestrator status
        st_orch, orch = _dispatch(srv, "GET", "/api/orchestrator")
        assert st_orch == 200 and orch["ok"] is True and "orchestrator" in orch
        assert "enabled" in orch["orchestrator"]
    finally:
        srv.server_close()


def test_api_board_applications_access_and_review(tmp_path: Path) -> None:
    # 1. Disabled community -> 403 on POST
    repo_dis = _init_repo(tmp_path / "repo_dis", repo_id="repo-dis")
    epic.init_epic(repo_dis / "specs" / "EPIC_001_DIS", "EPIC_001_DIS", "Disabled", light=True)
    srv_dis = cns_site.create_live_server(repo_dis, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        st_g, d_g = _dispatch(srv_dis, "GET", "/api/board/applications")
        assert st_g == 200 and d_g["enabled"] is False and d_g["applications"] == []
        st_p, d_p = _dispatch(
            srv_dis,
            "POST",
            "/api/board/applications",
            body={"action": "decline", "application_id": "APP-1"},
            headers={"X-SwarmCNS-CSRF": srv_dis.cns_csrf_token},
        )
        assert st_p == 403 and d_p["error"] == "forbidden"
    finally:
        srv_dis.server_close()

    # 2. Non-leader member in multi_user mode -> 403 on POST and empty GET list
    repo_mem = _init_repo(
        tmp_path / "repo_mem",
        repo_id="repo-mem",
        multi_user=True,
        user_email="bob@example.com",
        user_name="Bob",
        extra_cfg="community:\n  applications_enabled: true\n",
    )
    epic.init_epic(repo_mem / "specs" / "EPIC_001_MEM", "EPIC_001_MEM", "Member", light=True)
    def _make_ed25519(seed_byte: bytes, comment: str) -> tuple[str, str]:
        blob = (11).to_bytes(4, "big") + b"ssh-ed25519" + (32).to_bytes(4, "big") + (seed_byte * 32)
        b64 = base64.b64encode(blob).decode("ascii")
        fp = "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode("ascii").rstrip("=")
        return f"ssh-ed25519 {b64} {comment}", fp

    key1, fp1 = _make_ed25519(b"A", "contrib1@host")
    key2, fp2 = _make_ed25519(b"B", "contrib2@host")
    apps_payload = {
        "schema_version": 1,
        "applications": {
            "APP-10": {
                "application_id": "APP-10",
                "github_handle": "contrib-1",
                "ssh_pub_key": key1,
                "ssh_key_fingerprint": fp1,
                "status": "pending",
                "submitted_at": "2026-12-06T12:00:00Z",
            },
            "APP-11": {
                "application_id": "APP-11",
                "github_handle": "contrib-2",
                "ssh_pub_key": key2,
                "ssh_key_fingerprint": fp2,
                "status": "pending",
                "submitted_at": "2026-12-06T12:05:00Z",
            },
        },
        "challenges": {},
    }
    cns_board.atomic_write_json(cns_board.board_dir(repo_mem) / "applications.json", apps_payload)
    srv_mem = cns_site.create_live_server(repo_mem, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        st_m_g, d_m_g = _dispatch(srv_mem, "GET", "/api/board/applications")
        assert st_m_g == 200 and d_m_g["enabled"] is True and d_m_g["is_leader"] is False
        assert d_m_g["applications"] == []

        st_m_p, d_m_p = _dispatch(
            srv_mem,
            "POST",
            "/api/board/applications",
            body={"action": "accept", "application_id": "APP-10"},
            headers={"X-SwarmCNS-CSRF": srv_mem.cns_csrf_token},
        )
        assert st_m_p == 403 and d_m_p["error"] == "forbidden"
    finally:
        srv_mem.server_close()

    # 3. Leader in multi_user mode -> can inspect, accept, and decline
    repo_ldr = _init_repo(
        tmp_path / "repo_ldr",
        repo_id="repo-ldr",
        multi_user=True,
        user_email="alice@example.com",
        user_name="Alice",
        extra_cfg="community:\n  applications_enabled: true\n",
    )
    epic.init_epic(repo_ldr / "specs" / "EPIC_001_LDR", "EPIC_001_LDR", "Leader", light=True)
    cns_board.atomic_write_json(cns_board.board_dir(repo_ldr) / "applications.json", apps_payload)
    srv_ldr = cns_site.create_live_server(repo_ldr, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        tok = srv_ldr.cns_csrf_token
        st_l_g, d_l_g = _dispatch(srv_ldr, "GET", "/api/board/applications")
        assert st_l_g == 200 and d_l_g["enabled"] is True and d_l_g["is_leader"] is True
        assert len(d_l_g["applications"]) == 2

        st_acc, d_acc = _dispatch(
            srv_ldr,
            "POST",
            "/api/board/applications",
            body={"action": "accept", "application_id": "APP-10"},
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_acc == 200 and d_acc["ok"] is True and d_acc["result"]["accepted"] is True

        st_dec, d_dec = _dispatch(
            srv_ldr,
            "POST",
            "/api/board/applications",
            body={"action": "decline", "application_id": "APP-11", "reason": "Full roster"},
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_dec == 200 and d_dec["ok"] is True and d_dec["result"]["declined"] is True
    finally:
        srv_ldr.server_close()


def test_api_templates_apply_blueprint_and_quick_add_template(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "tpl_repo", repo_id="tpl-repo")
    epic.init_epic(repo / "specs" / "EPIC_001_TPL", "EPIC_001_TPL", "Templates", light=True)

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        tok = srv.cns_csrf_token
        st_tpl, d_tpl = _dispatch(srv, "GET", "/api/templates")
        assert st_tpl == 200 and d_tpl["ok"] is True
        tpl_names = {t["name"] for t in d_tpl["templates"]}
        expected_10 = {
            "crucible",
            "formal-verify",
            "cold-eye-align",
            "cross-seam-hunt",
            "human-gate",
            "visual-qa",
            "ui-showcase-deck",
            "autoresearch-run",
            "lean-sorry-fill",
            "lean-audit",
        }
        assert expected_10.issubset(tpl_names)
        assert len(d_tpl["blueprints"]) >= 5

        st_qa, d_qa = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={"epic_id": "EPIC_001_TPL", "template": "crucible", "variables": {"topic": "Rate Limiting"}},
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_qa == 200 and d_qa["ok"] is True
        cid = d_qa["result"]["card_id"]
        item = next(it for it in d_qa["snapshot"]["items"] if it["id"] == cid and it["epic_id"] == "EPIC_001_TPL")
        assert "Rate Limiting" in item["title"]

        st_bp, d_bp = _dispatch(
            srv,
            "POST",
            "/api/templates/apply-blueprint",
            body={"epic_id": "EPIC_001_TPL", "blueprint": "hardened-epic", "variables": {"feature": "Portfolio"}},
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_bp == 200 and d_bp["ok"] is True
        assert len(d_bp["result"]["created_ids"]) >= 2
    finally:
        srv.server_close()


def test_p2_01_http_gate_cross_origin_get_readonly_post_and_other_verbs(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "gate_repo", repo_id="gate-repo")
    epic.init_epic(repo / "specs" / "EPIC_001_GAT", "EPIC_001_GAT", "HTTP Gate", light=True)

    # Read-only server (writable=False)
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        tok = srv_ro.cns_csrf_token
        # 1. Cross-origin GET /api/settings/detect-models -> 403 (blocks blind loopback SSRF probe)
        st_sfs, d_sfs = _dispatch(
            srv_ro,
            "GET",
            "/api/settings/detect-models?base_url=http://127.0.0.1:11434/v1",
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        assert st_sfs == 403 and d_sfs["error"] == "invalid_origin"

        st_orig, d_orig = _dispatch(
            srv_ro,
            "GET",
            "/api/settings/detect-models?base_url=http://127.0.0.1:11434/v1",
            headers={"Origin": "https://evil.example"},
        )
        assert st_orig == 403 and d_orig["error"] == "invalid_origin"

        # Cross-port loopback Origin on GET /api/snapshot.json -> 403
        st_port, d_port = _dispatch(
            srv_ro,
            "GET",
            "/api/snapshot.json",
            headers={"Origin": "http://127.0.0.1:1"},
        )
        assert st_port == 403 and d_port["error"] == "invalid_origin"

        # 2. Top-level browser navigation GET / with Sec-Fetch-Site: cross-site (no Origin) still returns 200
        st_nav, _ = _dispatch(srv_ro, "GET", "/", headers={"Sec-Fetch-Site": "cross-site"})
        assert st_nav == 200

        # GET / with non-loopback Origin -> 403
        st_nav_orig, d_nav_orig = _dispatch(srv_ro, "GET", "/", headers={"Origin": "https://evil.example"})
        assert st_nav_orig == 403 and d_nav_orig["error"] == "invalid_origin"

        # 3. Cross-origin POST on read-only repo -> 403 (precedes 405 read_only_server)
        st_ro_orig, d_ro_orig = _dispatch(
            srv_ro,
            "POST",
            "/api/sentinels",
            body={"action": "set", "slug": "x", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok, "Origin": "https://evil.example"},
        )
        assert st_ro_orig == 403 and d_ro_orig["error"] == "invalid_origin"

        st_ro_sfs, d_ro_sfs = _dispatch(
            srv_ro,
            "POST",
            "/api/sentinels",
            body={"action": "set", "slug": "x", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok, "Sec-Fetch-Site": "same-site"},
        )
        assert st_ro_sfs == 403 and d_ro_sfs["error"] == "invalid_origin"

        # 4. Cross-origin PUT / DELETE / PATCH -> 403; same-origin/no-Origin PUT / DELETE / PATCH -> 405
        for verb in ("PUT", "DELETE", "PATCH"):
            st_v_bad, d_v_bad = _dispatch(srv_ro, verb, "/api/sentinels", headers={"Origin": "https://evil.example"})
            assert st_v_bad == 403 and d_v_bad["error"] == "invalid_origin"
            st_v_sfs, d_v_sfs = _dispatch(srv_ro, verb, "/api/sentinels", headers={"Sec-Fetch-Site": "cross-site"})
            assert st_v_sfs == 403 and d_v_sfs["error"] == "invalid_origin"
            st_v_ok, d_v_ok = _dispatch(srv_ro, verb, "/api/sentinels")
            assert st_v_ok == 405 and d_v_ok["error"] == "method_not_allowed"
    finally:
        srv_ro.server_close()


def test_p2_03_quick_add_template_forwards_awaiting_question_acceptance_key_facts_extra_meta(tmp_path: Path) -> None:
    import shutil
    import cns_config

    cns_config.clear_module_hook_cache()
    repo = _init_repo(tmp_path / "qa_tpl_repo", repo_id="qa-tpl-repo", extra_cfg="modules: [experiments]\n")
    shutil.copytree(
        ROOT / "modules" / "experiments",
        repo / "eos" / "modules" / "experiments",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    cns_config.clear_module_hook_cache()

    ep_dir = repo / "specs" / "EPIC_001_QAT"
    epic.init_epic(ep_dir, "EPIC_001_QAT", "Quick Add Template Fields", light=True)

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        tok = srv.cns_csrf_token
        # 1. human-gate via POST /api/card/quick-add preserves awaiting, question, acceptance, key_facts
        st_hg, d_hg = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={
                "epic_id": "EPIC_001_QAT",
                "template": "human-gate",
                "variables": {"gate_name": "v1.0 Release"},
            },
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_hg == 200 and d_hg["ok"] is True
        hg_id = d_hg["result"]["card_id"]

        # 2. autoresearch-run via POST /api/card/quick-add preserves stage EXP and extra_meta (wave as int)
        st_exp, d_exp = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={
                "epic_id": "EPIC_001_QAT",
                "template": "autoresearch-run",
                "variables": {"wave": "3", "hypothesis": "Cosine LR", "metric_name": "val_loss", "metric_direction": "min"},
            },
            headers={"X-SwarmCNS-CSRF": tok},
        )
        assert st_exp == 200 and d_exp["ok"] is True
        exp_id = d_exp["result"]["card_id"]
        assert exp_id == "EXP-01"

        ep = epic.load_epic(ep_dir)
        cards, errs = epic.load_cards(ep)
        assert errs == []
        hg = cards[hg_id]
        assert hg.meta.get("awaiting") == "owner"
        assert hg.meta.get("question") == "Approve v1.0 Release for release / next wave?"
        assert "Project Owner has reviewed evidence" in hg.body
        assert "Template: human-gate (awaiting: owner)" in hg.body
        assert epic.PLACEHOLDER_ACCEPTANCE not in hg.body
        assert epic.PLACEHOLDER_KEY_FACTS not in hg.body

        exp_c = cards[exp_id]
        assert exp_c.stage == "EXP"
        assert exp_c.meta.get("wave") == 3 and type(exp_c.meta.get("wave")) is int
        assert exp_c.meta.get("metric_name") == "val_loss"
        assert exp_c.meta.get("metric_direction") == "min"
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 3. Frontend HTML/JS/CSS Invariants & Node Routing/Escaping Verification
# ---------------------------------------------------------------------------


def test_rendered_html_css_core_tabs_zero_cdn_and_accessibility_invariants(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "html_repo", repo_id="html-repo")
    epic.init_epic(repo / "specs" / "EPIC_001_HTM", "EPIC_001_HTM", "HTML", light=True)
    snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
    html_doc = cns_site.render_site_html(snap, live_api_url="/api/snapshot.json", writable=False, csrf_token="tok")

    # 6 core tabs in <nav class="tabs">
    nav_m = re.search(r'<nav class="tabs"[^>]*>(.*?)</nav>', html_doc, re.S)
    assert nav_m is not None
    nav_html = nav_m.group(1)
    tab_ids = re.findall(r'data-tab="([^"]+)"', nav_html)
    assert tab_ids == ["overview", "kanban", "epics", "graphs", "audit", "chronology"]
    for label in ("Overview", "Kanban", "Epics &amp; Specs", "Graphs", "Audit &amp; Rules", "Chronology"):
        assert label in nav_html
    for legacy_id in ("tab-dag", "tab-knowledge", "tab-reasoning"):
        assert legacy_id not in nav_html
    assert "Dependency Graph" not in nav_html
    assert "Knowledge Graph" not in nav_html

    # Unclipped Modules container: 0 static DOM inside index.html, mounted outside .tabs inside .tabs-bar
    assert 'id="modulesMenuWrap"' not in (FRAMEWORK / "site_assets" / "index.html").read_text(encoding="utf-8")
    css_text = (FRAMEWORK / "site_assets" / "styles.css").read_text(encoding="utf-8")
    tabs_bar_m = re.search(r"\.tabs-bar\s*\{([^}]*)\}", css_text)
    assert tabs_bar_m is not None and "overflow: hidden" not in tabs_bar_m.group(1)

    # Zero external CDN URLs and zero openDialogSafe
    for bad in ("cdn.", "unpkg.com", "jsdelivr", "cdnjs", "fonts.googleapis", "<script src=\"http", "<link rel=\"stylesheet\" href=\"http"):
        assert bad not in html_doc.lower()
    assert "openDialogSafe" not in html_doc

    # Accessibility reduced-motion & Light/Dark actor tokens
    assert "@media (prefers-reduced-motion: reduce)" in css_text
    for idx in range(8):
        assert f"--actor-{idx}-light:" in css_text
        assert f"--actor-{idx}-dark:" in css_text
        assert f"--actor-{idx}:" in css_text


def test_node_hash_redirects_dag_cleanup_and_modules_zero_dom() -> None:
    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

function createFakeEnv(initialSnap, initialHash) {
  const listeners = new Map();
  const historyCalls = [];
  const resizeStats = { observed: 0, disconnected: 0 };
  const byId = new Map();

  function makeClassList(el) {
    const getSet = () => new Set(String(el.className || "").split(/\s+/).filter(Boolean));
    return {
      add: (...c) => { const s = getSet(); c.forEach((x) => s.add(x)); el.className = Array.from(s).join(" "); },
      remove: (...c) => { const s = getSet(); c.forEach((x) => s.delete(x)); el.className = Array.from(s).join(" "); },
      toggle: (c, force) => {
        const s = getSet();
        const on = force !== undefined ? Boolean(force) : !s.has(c);
        if (on) s.add(c); else s.delete(c);
        el.className = Array.from(s).join(" ");
        return on;
      },
      contains: (c) => getSet().has(c),
    };
  }

  function makeEl(tag, attrs = {}) {
    const el = {
      tagName: tag.toUpperCase(),
      id: attrs.id || "",
      className: attrs.className || "",
      dataset: { ...(attrs.dataset || {}) },
      attrs: { ...attrs },
      children: [],
      parentNode: null,
      style: {},
      hidden: Boolean(attrs.hidden),
      value: attrs.value || "",
      checked: Boolean(attrs.checked),
      open: false,
      _html: "",
      _text: attrs.textContent || "",
      _listeners: new Map(),
      get innerHTML() { return this._html; },
      set innerHTML(v) {
        this._html = String(v || "");
        this.children = [];
        // Parse lightweight elements with id= or data-* for querySelectorAll
        const re = /<([a-z0-9]+)([^>]*)>/gi;
        let m;
        while ((m = re.exec(this._html)) !== null) {
          const t = m[1];
          const a = m[2] || "";
          const child = makeEl(t);
          const idM = a.match(/\bid="([^"]+)"/);
          if (idM) {
            child.id = idM[1];
            byId.set(child.id, child);
          }
          const clsM = a.match(/\bclass="([^"]+)"/);
          if (clsM) child.className = clsM[1];
          const dataRe = /\bdata-([a-z0-9-]+)="([^"]*)"/g;
          let dm;
          while ((dm = dataRe.exec(a)) !== null) {
            const camel = dm[1].replace(/-([a-z])/g, (_, c) => c.toUpperCase());
            child.dataset[camel] = dm[2];
            child.attrs[`data-${dm[1]}`] = dm[2];
          }
          const apM = a.match(/\baria-pressed="([^"]*)"/);
          if (apM) child.attrs["aria-pressed"] = apM[1];
          child.parentNode = this;
          this.children.push(child);
        }
      },
      get textContent() { return this._text; },
      set textContent(v) { this._text = String(v == null ? "" : v); },
      setAttribute(k, v) {
        this.attrs[k] = String(v);
        if (k === "id") { this.id = String(v); byId.set(this.id, this); }
        if (k === "class") this.className = String(v);
      },
      getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
      appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
      remove() {
        if (this.parentNode) {
          this.parentNode.children = this.parentNode.children.filter((x) => x !== this);
          this.parentNode = null;
        }
        if (this.id) byId.delete(this.id);
      },
      insertBefore(c, ref) {
        c.parentNode = this;
        const idx = this.children.indexOf(ref);
        if (idx >= 0) this.children.splice(idx, 0, c);
        else this.children.push(c);
        if (c.id) byId.set(c.id, c);
        return c;
      },
      remove() {
        if (this.parentNode) {
          this.parentNode.children = this.parentNode.children.filter((x) => x !== this);
          this.parentNode = null;
        }
        if (this.id) byId.delete(this.id);
      },
      contains(target) {
        if (target === this) return true;
        return this.children.some((c) => c.contains && c.contains(target));
      },
      addEventListener(type, fn) {
        if (!this._listeners.has(type)) this._listeners.set(type, []);
        this._listeners.get(type).push(fn);
      },
      dispatchEvent(ev) {
        for (const fn of (this._listeners.get(ev.type) || [])) fn(ev);
      },
      click() { this.dispatchEvent({ type: "click", target: this, stopPropagation() {} }); },
      focus() {},
      scrollIntoView() {},
      getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600, width: 800, height: 600 }; },
      closest() { return null; },
      querySelectorAll(sel) {
        const out = [];
        const walk = (node) => {
          for (const c of node.children) {
            if (matchesSel(c, sel)) out.push(c);
            walk(c);
          }
        };
        walk(this);
        return out;
      },
      querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    };
    el.classList = makeClassList(el);
    if (el.id) byId.set(el.id, el);
    return el;
  }

  function matchesSel(el, sel) {
    if (sel.startsWith("#")) return el.id === sel.slice(1);
    if (sel.startsWith(".")) return el.classList.contains(sel.slice(1));
    const attrM = sel.match(/^\[([a-z0-9-]+)(?:="([^"]*)")?\]$/i);
    if (attrM) {
      const k = attrM[1];
      const val = attrM[2];
      const has = k in el.attrs || (k.startsWith("data-") && k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase()) in el.dataset);
      if (!has) return false;
      return val === undefined ? true : String(el.attrs[k]) === val;
    }
    return false;
  }

  const root = makeEl("html");
  const body = makeEl("body");
  root.appendChild(body);
  const metaTheme = makeEl("meta", { name: "color-scheme", content: "system" });
  const tabsBar = makeEl("div", { className: "tabs-bar" });
  const navTabs = makeEl("nav", { className: "tabs" });
  for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
    navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
  }
  const boardTab = makeEl("button", { id: "tab-board", className: "tab-btn", dataset: { tab: "board" }, hidden: true });
  navTabs.appendChild(boardTab);
  const collapseBtn = makeEl("button", { id: "tabCollapseAllBtn" });
  tabsBar.appendChild(navTabs);
  tabsBar.appendChild(collapseBtn);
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
    "inspectorDialog", "inspectorTitle", "inspectorBadges", "inspectorBody", "cmdPalette", "cmdPaletteInput",
    "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap", "exportMenuBtn", "exportDropdown", "toastStack",
    "topInboxBtn", "topInboxUnreadBadge", "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn",
    "portfolioCountBadge", "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner"
  ]) {
    if (!byId.has(id)) body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
  }

  const store = new Map();
  const windowObj = {
    location: { hash: initialHash, search: "", pathname: "/" },
    history: {
      replaceState(_s, _t, url) {
        historyCalls.push(url);
        if (String(url).startsWith("#")) windowObj.location.hash = String(url);
      },
    },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
    },
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    dispatchEvent(ev) {
      for (const fn of (listeners.get(ev.type) || [])) fn(ev);
    },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: initialSnap,
    __EOS_LIVE_API__: null,
    __EOS_RUNTIME__: { writable: false, repo_id: "r1", is_multi_repo: true, portfolio: [{ repo_id: "r1" }, { repo_id: "r2" }] },
  };

  const documentObj = {
    body,
    documentElement: root,
    hidden: false,
    activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    querySelector: (sel) => {
      if (sel === 'meta[name="color-scheme"]') return metaTheme;
      if (sel === ".tabs-bar") return tabsBar;
      if (sel === "main.main") return mainEl;
      return body.querySelector(sel);
    },
    querySelectorAll: (sel) => body.querySelectorAll(sel),
    createElement: (tag) => makeEl(tag),
    addEventListener(type, fn) {
      if (!listeners.has(`doc:${type}`)) listeners.set(`doc:${type}`, []);
      listeners.get(`doc:${type}`).push(fn);
    },
  };

  const ctx = {
    window: windowObj,
    document: documentObj,
    localStorage: windowObj.localStorage,
    history: windowObj.history,
    HTMLDialogElement: function () {},
    AbortController,
    ResizeObserver: class {
      observe() { resizeStats.observed += 1; }
      disconnect() { resizeStats.disconnected += 1; }
    },
    URL,
    Blob,
    setTimeout,
    clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    requestAnimationFrame: () => 1,
    cancelAnimationFrame: () => {},
    console,
    Intl,
  };
  ctx.HTMLDialogElement.prototype = { closedBy: "any" };
  ctx.globalThis = ctx;

  const js = fs.readFileSync("framework/site_assets/app.js", "utf8");
  vm.runInNewContext(js, ctx);
  return { windowObj, documentObj, byId, navTabs, tabsBar, historyCalls, resizeStats };
}

const baseSnap = {
  meta: { repo_id: "r1", repo_name: "Repo 1", cns_version: "0.9.0", generated_at: "2026-12-06T12:00:00Z", counts: { items: 2, epics: 1 }, enabled_modules: [] },
  streams: [{ id: "specs", title: "Specs" }],
  epics: [{ id: "EPIC_001_T", title: "Test", stream_id: "specs", stream_title: "Specs", status_summary: { total: 2, done: 1 } }],
  items: [
    { uid: "EPIC_001_T/S1-01", id: "S1-01", epic_id: "EPIC_001_T", title: "First", status: "done", effective_status: "done", item_kind: "card", depends_on: [] },
    { uid: "EPIC_001_T/S1-02", id: "S1-02", epic_id: "EPIC_001_T", title: "Second", status: "todo", effective_status: "ready", item_kind: "card", depends_on: ["S1-01"] },
  ],
  dag: {
    nodes: [
      { uid: "EPIC_001_T/S1-01", id: "S1-01", epic_id: "EPIC_001_T", title: "First", status: "done", effective_status: "done" },
      { uid: "EPIC_001_T/S1-02", id: "S1-02", epic_id: "EPIC_001_T", title: "Second", status: "todo", effective_status: "ready" },
    ],
    edges: [{ from: "EPIC_001_T/S1-02", to: "EPIC_001_T/S1-01", rel: "depends_on" }],
  },
  knowledge: { nodes: [{ id: "K1", kind: "card", label: "S1-01" }], edges: [] },
  decisions: [],
  owner_inbox: [],
  audit: {},
  board: {},
};

// Case 1: #dag redirect + Modules 0 DOM when unused + stopDagRuntime() on switch to Knowledge & leaving tab
const env1 = createFakeEnv(JSON.parse(JSON.stringify(baseSnap)), "#dag");
assert.strictEqual(env1.byId.get("modulesMenuWrap"), undefined, "Modules wrap must be absent (0 DOM) when enabled_modules is empty");
assert.strictEqual(env1.byId.get("panel-module"), undefined, "Module panel must be absent when enabled_modules is empty");
assert.strictEqual(env1.byId.get("tab-graphs").attrs["aria-selected"], "true", "#dag must activate graphs tab");
assert.strictEqual(env1.byId.get("panel-graphs").classList.contains("active"), true);
assert(env1.byId.get("panel-graphs").innerHTML.includes('data-graphs-mode="dag" aria-pressed="true"'), "#dag must select Dependency DAG sub-mode");
assert(env1.resizeStats.observed >= 1, "renderDag should register ResizeObserver");

// Switch sub-mode to Knowledge Graph -> must call stopDagRuntime()
const kgBtn = env1.byId.get("panel-graphs").querySelector('[data-graphs-mode="knowledge"]');
assert(kgBtn, "Knowledge sub-mode button missing");
kgBtn.click();
assert(env1.resizeStats.disconnected >= 1, "Switching DAG -> Knowledge must invoke stopDagRuntime()");
assert(env1.byId.get("panel-graphs").innerHTML.includes('data-graphs-mode="knowledge" aria-pressed="true"'));

// Hashchange back to #dag, then navigate away to #overview -> stopDagRuntime() again
env1.windowObj.location.hash = "#dag";
env1.windowObj.dispatchEvent({ type: "hashchange" });
assert(env1.resizeStats.observed >= 2);
const beforeLeave = env1.resizeStats.disconnected;
env1.byId.get("tab-overview").click();
assert(env1.resizeStats.disconnected > beforeLeave, "Leaving Graphs tab must invoke stopDagRuntime()");

// Case 2: #knowledge redirect directly on boot
const env2 = createFakeEnv(JSON.parse(JSON.stringify(baseSnap)), "#knowledge");
assert.strictEqual(env2.byId.get("tab-graphs").attrs["aria-selected"], "true");
assert(env2.byId.get("panel-graphs").innerHTML.includes('data-graphs-mode="knowledge" aria-pressed="true"'));

// Case 3: #reasoning redirects to overview when theory is disabled, and to #module:theory when enabled
const env3 = createFakeEnv(JSON.parse(JSON.stringify(baseSnap)), "#reasoning");
assert.strictEqual(env3.byId.get("tab-overview").attrs["aria-selected"], "true");

const modSnap = JSON.parse(JSON.stringify(baseSnap));
modSnap.meta.enabled_modules = ["lean", "theory"];
modSnap.reasoning = { counts: { claims: 1, links: 0 }, claims: [], links: [] };
modSnap.modules = { lean: { summary: { theorems: 4, proved: 3, remaining_sorrys: 1 }, files: [] } };
const env4 = createFakeEnv(modSnap, "#reasoning");
const modWrap = env4.byId.get("modulesMenuWrap");
assert(modWrap, "Modules wrap must render when enabled_modules is non-empty");
assert.strictEqual(modWrap.parentNode, env4.tabsBar, "Modules menu must mount inside .tabs-bar");
assert(!env4.navTabs.children.includes(modWrap), "Modules menu must sit OUTSIDE scrollable .tabs <nav>");
assert.strictEqual(env4.byId.get("panel-module").classList.contains("active"), true);
assert(env4.byId.get("modulesMenuBtn").innerHTML.includes("Theory"), "#reasoning must select theory module on boot");
const leanModItem = env4.byId.get("modulesDropdown").querySelector('[data-open-module="lean"]');
assert(leanModItem, "lean module dropdown item must exist");
leanModItem.click();
assert(env4.historyCalls.includes("#module:lean"), "Selecting lean module must update hash to #module:lean");
console.log("NODE_ROUTING_OK");
'''
    out = _run_node(script)
    assert "NODE_ROUTING_OK" in out


def test_node_xss_escaping_across_all_new_v10_surfaces() -> None:
    script = r'''
const assert = require("assert");
const app = require("./framework/site_assets/app.js");

const XSS_1 = '<img src=x onerror=alert(1)>';
const XSS_2 = '"><svg onload=alert(2)>';
const XSS_3 = '</script><script>alert(3)</script>';

const snap = {
  meta: {
    repo_id: `repo-${XSS_1}`,
    repo_name: `Repo ${XSS_2}`,
    enabled_modules: ["lean", "experiments", "releases", "ops", "custom"],
  },
  epics: [
    { id: `EPIC_001_${XSS_1}`, title: `Epic ${XSS_2}`, stream_id: "specs", status_summary: { total: 2, done: 1 } },
  ],
  items: [
    {
      uid: `EPIC_001_${XSS_1}/S1-01`,
      id: "S1-01",
      epic_id: `EPIC_001_${XSS_1}`,
      title: `Card ${XSS_1} ${XSS_3}`,
      status: "in_progress",
      effective_status: "claimed",
      claimed: true,
      claimed_by: `actor-${XSS_2}`,
      created_at: "2026-12-06T09:00:00Z",
      updated_at: "2026-12-06T10:00:00Z",
      depends_on: [],
    },
    {
      uid: `EPIC_001_${XSS_1}/S1-02`,
      id: "S1-02",
      epic_id: `EPIC_001_${XSS_1}`,
      title: `Undated ${XSS_2}`,
      status: "todo",
      effective_status: "ready",
      depends_on: ["S1-01"],
    },
  ],
  progress_map: {
    nodes: [
      {
        uid: `EPIC_001_${XSS_1}/S1-01`,
        id: "S1-01",
        epic_id: `EPIC_001_${XSS_1}`,
        epic_title: `Epic ${XSS_2}`,
        title: `Node ${XSS_1} ${XSS_3}`,
        status: "in_progress",
        effective_status: "claimed",
        claimed: true,
        actor: `actor-${XSS_2}`,
        created_at: "2026-12-06T09:00:00Z",
        updated_at: "2026-12-06T10:00:00Z",
        depends_on: [],
      },
      {
        uid: `EPIC_001_${XSS_1}/S1-02`,
        id: "S1-02",
        epic_id: `EPIC_001_${XSS_1}`,
        epic_title: `Epic ${XSS_2}`,
        title: `Node2 ${XSS_2}`,
        status: "todo",
        effective_status: "ready",
        actor: "",
        depends_on: ["S1-01"],
      },
    ],
    edges: [{ from: `EPIC_001_${XSS_1}/S1-02`, to: `EPIC_001_${XSS_1}/S1-01`, rel: "depends_on" }],
  },
  modules: {
    lean: {
      summary: { total_declarations: 2, proved: 1, remaining_sorrys: 1 },
      files: [{ file: `Proof${XSS_1}.lean`, sorry_count: 1, status: XSS_2 }],
      audit_findings: [{ kind: XSS_3, file: XSS_1, line: 4, message: XSS_2 }],
    },
    experiments: {
      summary: { total_runs: 1, kept: 1 },
      runs: [{ id: `exp-${XSS_1}`, metric: `loss${XSS_2}`, decision: "keep", summary: XSS_3 }],
    },
    releases: {
      summary: { releases_count: 1 },
      releases: [{ tag: `v1.0${XSS_1}`, status: "ready", notes: XSS_2 }],
    },
    ops: {
      summary: { due_count: 1 },
      due_items: [{ id: `CRM-${XSS_1}`, contact: XSS_2, notes: XSS_3 }],
    },
    custom: {
      summary: { metric: XSS_1 },
      entries: [{ name: XSS_2, detail: XSS_3 }],
    },
  },
};

const pmData = app.buildProgressMapData(snap);
const outputs = [
  app.buildSubwayMapSvgString(pmData.nodes, pmData.edges, { colorMode: "actor" }),
  app.buildCompletionGridSvgString(pmData.nodes, snap.epics, { colorMode: "status" }),
  app.buildGanttTimelineSvgString(pmData.nodes, pmData.edges, { colorMode: "actor", nowMs: Date.parse("2026-12-06T11:00:00Z") }),
  app.buildEmbedSnippets({ mode: "subway", color: "actor", theme: "dark", baseUrl: `https://example.org/${XSS_1}`, applyUrl: `https://example.org/apply?q=${XSS_2}` }).iframeHtml,
  app.buildEmbedSnippets({ mode: "subway", color: "actor", theme: "dark", baseUrl: `https://example.org/${XSS_1}`, applyUrl: `https://example.org/apply?q=${XSS_2}` }).widgetHtml,
  app.buildModuleViewHtml("lean", snap),
  app.buildModuleViewHtml("experiments", snap),
  app.buildModuleViewHtml("releases", snap),
  app.buildModuleViewHtml("ops", snap),
  app.buildModuleViewHtml("custom", snap),
];

for (const html of outputs) {
  assert(!html.includes("<img src=x"), "Unescaped <img> XSS payload detected");
  assert(!html.includes("<svg onload="), "Unescaped <svg onload> XSS payload detected");
  assert(!html.includes("<script>alert"), "Unescaped <script> XSS payload detected");
}
assert(outputs[0].includes("&lt;img src=x") || outputs[0].includes("&lt;svg onload="), "Expected escaped payload entities in SVG");
assert(outputs[2].includes("Unscheduled (no timestamps)"), "Gantt must label undated cards without fabricating timestamps");
console.log("NODE_XSS_EXPORTS_OK");
'''
    out = _run_node(script)
    assert "NODE_XSS_EXPORTS_OK" in out


def test_node_dom_xss_sentinels_rule_health_applications_tooltip_and_embed_dialog() -> None:
    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const XSS = '<img src=x onerror=alert(9)>';
const XSS_ATTR = '"><svg onload=alert(8)>';

const byId = new Map();
function makeEl(tag, attrs = {}) {
  const el = {
    tagName: tag.toUpperCase(),
    id: attrs.id || "",
    className: attrs.className || "",
    dataset: { ...(attrs.dataset || {}) },
    attrs: { ...attrs },
    children: [],
    parentNode: null,
    style: {},
    hidden: Boolean(attrs.hidden),
    value: "",
    checked: false,
    open: false,
    _html: "",
    _listeners: new Map(),
    get innerHTML() { return this._html; },
    set innerHTML(v) {
      this._html = String(v || "");
      this.children = [];
      const re = /<([a-z0-9]+)([^>]*)>/gi;
      let m;
      while ((m = re.exec(this._html)) !== null) {
        const c = makeEl(m[1]);
        const idM = (m[2] || "").match(/\bid="([^"]+)"/);
        if (idM) { c.id = idM[1]; byId.set(c.id, c); }
        const dataRe = /\bdata-([a-z0-9-]+)="([^"]*)"/g;
        let dm;
        while ((dm = dataRe.exec(m[2] || "")) !== null) {
          const camel = dm[1].replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
          c.dataset[camel] = dm[2];
          c.attrs[`data-${dm[1]}`] = dm[2];
        }
        c.parentNode = this;
        this.children.push(c);
      }
    },
    textContent: "",
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") { this.id = String(v); byId.set(this.id, this); } },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    insertBefore(c) { return this.appendChild(c); },
    remove() {},
    contains: () => false,
    addEventListener(t, fn) { if (!this._listeners.has(t)) this._listeners.set(t, []); this._listeners.get(t).push(fn); },
    dispatchEvent(ev) { for (const fn of (this._listeners.get(ev.type) || [])) fn(ev); },
    click() { this.dispatchEvent({ type: "click", target: this, stopPropagation() {} }); },
    showModal() { this.open = true; },
    close() { this.open = false; },
    focus() {},
    scrollIntoView() {},
    getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600, width: 200, height: 80 }; },
    closest(sel) {
      if (sel === "[data-pm-uid]" && this.attrs["data-pm-uid"]) return this;
      return null;
    },
    querySelectorAll(sel) {
      const out = [];
      const walk = (n) => {
        for (const c of n.children) {
          const idM = sel.startsWith("#") && c.id === sel.slice(1);
          const clsM = sel.startsWith(".") && String(c.className || "").split(/\s+/).includes(sel.slice(1));
          const attrM = sel.match(/^\[([a-z0-9-]+)(?:="([^"]*)")?\]$/i);
          let attrHit = false;
          if (attrM) {
            attrHit = attrM_hit(c, attrM[1]) && (attrM[2] === undefined || String(c.attrs[attrM[1]]) === attrM[2]);
          }
          if (idM || clsM || attrHit) out.push(c);
          walk(c);
        }
      };
      walk(this);
      return out;
    },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    classList: {
      add(c) { const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean)); s.add(c); el.className = Array.from(s).join(" "); },
      remove(c) { const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean)); s.delete(c); el.className = Array.from(s).join(" "); },
      toggle(c, force) {
        const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
        const on = force !== undefined ? Boolean(force) : !s.has(c);
        if (on) s.add(c); else s.delete(c);
        el.className = Array.from(s).join(" ");
        return on;
      },
      contains: (c) => String(el.className || "").split(/\s+/).includes(c),
    },
  };
  if (el.id) byId.set(el.id, el);
  return el;
}
function attrM_hit(c, k) {
  return k in c.attrs || (k.startsWith("data-") && k.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase()) in c.dataset);
}

const body = makeEl("body");
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "board"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
  body.appendChild(makeEl("section", { id: `panel-${t}`, className: "tab-panel" }));
}
tabsBar.appendChild(navTabs);
body.appendChild(tabsBar);
for (const id of [
  "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
  "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "inspectorDialog", "inspectorTitle", "inspectorBadges", "inspectorBody", "cmdPalette", "cmdPaletteInput",
  "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap", "exportMenuBtn", "exportDropdown", "toastStack",
  "topInboxBtn", "topInboxUnreadBadge", "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn",
  "portfolioCountBadge", "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner", "tabCollapseAllBtn"
]) {
  if (!byId.has(id)) body.appendChild(makeEl("div", { id }));
}

const snap = {
  meta: { repo_id: "r1", repo_name: "Repo 1", counts: { items: 1, epics: 1 }, enabled_modules: ["lean"] },
  streams: [{ id: "specs", title: "Specs" }],
  epics: [{ id: "EPIC_001_X", title: `Epic ${XSS}`, stream_id: "specs", status_summary: { total: 1, done: 0 } }],
  items: [{ uid: "EPIC_001_X/S1-01", id: "S1-01", epic_id: "EPIC_001_X", title: `Title ${XSS}`, status: "todo", effective_status: "ready", item_kind: "card", depends_on: [] }],
  progress_map: {
    nodes: [{ uid: "EPIC_001_X/S1-01", id: "S1-01", epic_id: "EPIC_001_X", title: `PM ${XSS}`, status: "todo", effective_status: "ready", actor: `act${XSS_ATTR}`, depends_on: [] }],
    edges: [],
  },
  sentinels: [{ slug: `wave-${XSS}`, status: "BLOCKED", head_sha: "abc123", ci_verified_green: false, error_summary: `Err ${XSS_ATTR}`, notes: `Note ${XSS}`, by_agent: `bot-${XSS}` }],
  orchestrator: { enabled: true, mode: "advisory", effective_policy: { root_human_handle: "alice", leader_type: "human" }, circuit_breaker: { tripped: false }, pending_escalations: [] },
  community: { applications_enabled: true, pending_applications: 1, total_applications: 1 },
  board: {
    active_count: 1,
    human_roster: [{ handle: "alice", role: "leader", uid: "u-alice" }],
    messages: [],
    human_attention_items: [
      { id: "MSG-1", kind: "note", from_agent: "bot", message: "FYI msg", unread: true },
      { id: "MSG-2", kind: "question", from_agent: "bot", message: "Need reply", unread: true, needs_human: true },
    ],
    unread_human_count: 2,
  },
  decisions: [],
  owner_inbox: [],
  audit: {},
};

const metaTheme = makeEl("meta", { name: "color-scheme", content: "system" });
const ctx = {
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  window: {
    location: { hash: "#overview", search: "", pathname: "/" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    addEventListener() {},
    matchMedia: () => ({ matches: false }),
    innerWidth: 1280,
    innerHeight: 800,
    __EOS_SNAPSHOT__: snap,
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {
      writable: true,
      repo_id: "r1",
      is_multi_repo: true,
      portfolio: [{ repo_id: "r1" }, { repo_id: "r2" }],
      rules_check_api: "/api/rules-check",
      applications_api: "/api/board/applications",
      sentinels_api: "/api/sentinels",
      orchestrator_api: "/api/orchestrator",
    },
  },
  document: {
    body,
    documentElement: makeEl("html"),
    hidden: false,
    activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    querySelector: (s) => (s === 'meta[name="color-scheme"]' ? metaTheme : s === ".tabs-bar" ? tabsBar : s === "main.main" ? body : body.querySelector(s)),
    querySelectorAll: (s) => body.querySelectorAll(s),
    createElement: (t) => makeEl(t),
    addEventListener() {},
  },
  fetch: async (url) => {
    if (String(url).includes("rules-check")) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          report: {
            counts: { errors: 1, warnings: 0, info: 0 },
            scanned_files: ["AGENTS.md"],
            epics_scanned: 1,
            findings: [{ layer: "L1_host_safety", severity: "error", code: "RL-04", file: `F${XSS}.md`, line: 3, summary: `Sum ${XSS_ATTR}`, excerpt: `Ex ${XSS}`, recommendation: `Fix ${XSS}` }],
          },
        }),
      };
    }
    if (String(url).includes("applications")) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          enabled: true,
          is_leader: true,
          applications: [{ application_id: "APP-1", github_handle: `user${XSS}`, role_requested: "contributor", status: "pending", hardware: `GPU ${XSS_ATTR}`, submitted_at: "2026-12-06" }],
        }),
      };
    }
    return { ok: true, status: 200, json: async () => ({ ok: true }) };
  },
  HTMLDialogElement: function () {},
  AbortController,
  URL,
  Blob,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  console,
  Intl,
};
ctx.HTMLDialogElement.prototype = { closedBy: "any" };
ctx.globalThis = ctx;

vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), ctx);

(async () => {
  // 1. Trigger Tooltip on Progress Map node in Overview
  const canvasWrap = byId.get("pmCanvasWrap");
  assert(canvasWrap, "pmCanvasWrap should exist");
  const fakeNode = makeEl("g", { "data-pm-uid": "EPIC_001_X/S1-01" });
  canvasWrap.dispatchEvent({ type: "mouseover", target: fakeNode, clientX: 100, clientY: 120 });
  const tip = byId.get("pmFloatingTooltip");
  assert(tip && tip.innerHTML.includes("&lt;img src=x"), "Tooltip must escape XSS payload");
  assert(!tip.innerHTML.includes("<img src=x"), "Tooltip must not contain raw <img>");

  // 2. Open Embed Dialog and check https://-only rejection
  byId.get("pmEmbedBtn").click();
  const embedApply = byId.get("embedOptApplyUrl");
  const embedWarn = byId.get("embedApplyWarn");
  assert(embedApply && embedWarn, "Embed dialog controls must exist");
  embedApply.value = "javascript:alert(1)";
  embedApply.dispatchEvent({ type: "input" });
  assert.strictEqual(embedWarn.hidden, false, "javascript: URL must show warning");
  assert(!byId.get("embedCodeIframe").textContent.includes("javascript:"), "javascript: URL must be omitted");

  // 3. Audit & Rules -> Rule Health XSS escaping
  byId.get("tab-audit").click();
  await new Promise((r) => setTimeout(r, 30));
  const auditHtml = byId.get("panel-audit").innerHTML;
  assert(auditHtml.includes("Rule Health"), "Audit & Rules must render Rule Health card");
  assert(!auditHtml.includes("<img src=x") && !auditHtml.includes("<svg onload="), "Rule Health must escape XSS");

  // 4. Board & Swarms -> Sentinels + Applications XSS escaping + Action-Intent Badges
  byId.get("tab-board").click();
  await new Promise((r) => setTimeout(r, 30));
  const boardHtml = byId.get("panel-board").innerHTML;
  assert(boardHtml.includes("Overnight Chaining Sentinels"), "Board must render Sentinels");
  assert(boardHtml.includes("Community Applications Queue"), "Board must render Applications");
  assert(boardHtml.includes("FYI · No Action Needed"), "Board must render FYI badge for note");
  assert(boardHtml.includes("Decision / Reply Needed"), "Board must render Decision/Reply Needed badge for question");
  assert(!boardHtml.includes("<img src=x") && !boardHtml.includes("<svg onload="), "Sentinels & Applications must escape XSS");

  // 5. Command Palette includes Graphs / Audit & Rules / Portfolio / Modules
  byId.get("cmdPaletteBtn").click();
  const cmdHtml = byId.get("cmdPaletteList").innerHTML;
  assert(cmdHtml.includes("Graphs: Dependency DAG"));
  assert(cmdHtml.includes("Graphs: Knowledge Graph"));
  assert(cmdHtml.includes("Audit &amp; Rules (Rule Health)"));
  assert(cmdHtml.includes("Open Multi-Repo Portfolio Drawer"));
  assert(cmdHtml.includes("Module: Lean 4 Proofs"));
  console.log("NODE_DOM_SURFACES_OK");
})();
'''
    out = _run_node(script)
    assert "NODE_DOM_SURFACES_OK" in out


def test_node_embed_validation_action_intent_actor_hash_and_exports() -> None:
    script = r'''
const assert = require("assert");
const app = require("./framework/site_assets/app.js");

// Embed https://-only validation
assert.strictEqual(app.validateEmbedHttpsUrl("").empty, true);
assert.strictEqual(app.validateEmbedHttpsUrl("").valid, true);
assert.strictEqual(app.validateEmbedHttpsUrl("https://example.org/apply").valid, true);
for (const bad of [
  "javascript:alert(1)",
  "http://example.org/apply",
  "data:text/html,<script>alert(1)</script>",
  "https://user:pass@example.org/apply",
  "not-a-url",
]) {
  const res = app.validateEmbedHttpsUrl(bad);
  assert.strictEqual(res.valid, false, `Expected ${bad} to be rejected`);
  const snips = app.buildEmbedSnippets({ mode: "gantt", color: "actor", theme: "dark", applyUrl: bad });
  assert(!snips.iframeSrc.includes("apply="), `Invalid URL ${bad} must be omitted from iframeSrc`);
  assert(!snips.widgetHtml.includes("apply-url="), `Invalid URL ${bad} must be omitted from widgetHtml`);
}
const okSnip = app.buildEmbedSnippets({ mode: "grid", color: "actor", theme: "light", applyUrl: "https://example.org/join" });
assert(okSnip.iframeSrc.includes("mode=grid&color=actor&theme=light&apply="));
assert(okSnip.widgetHtml.includes('apply-url="https://example.org/join"'));

// Action-intent classification
for (const infoKind of ["note", "handoff", "answer", "checkin"]) {
  assert.strictEqual(app.isActionableBoardMessage({ kind: infoKind }), false, `${infoKind} should be FYI`);
}
for (const actKind of ["question", "request", "proposal", "escalation", "warning", "directive"]) {
  assert.strictEqual(app.isActionableBoardMessage({ kind: actKind }), true, `${actKind} should be actionable`);
}
assert.strictEqual(app.isActionableBoardMessage({ kind: "note", needs_human: true }), true);

// FNV-1a actor hashing determinism
const idx1 = app.getActorColorIndex("alice");
const idx2 = app.getActorColorIndex("alice");
assert.strictEqual(idx1, idx2);
assert(idx1 >= 0 && idx1 <= 7);
assert.strictEqual(app.getActorColorVar("alice"), `var(--actor-${idx1})`);
assert.strictEqual(app.getActorColorVar(""), "var(--text-muted)");

// Tab export engine for graphs & module
app.setTestSnapshot({
  meta: { repo_id: "r1", enabled_modules: ["lean"] },
  dag: { nodes: [{ uid: "E/C1", epic_id: "E" }], edges: [] },
  knowledge: { nodes: [{ id: "K1" }], edges: [] },
  modules: { lean: { summary: { theorems: 2 } } },
});
const gPayload = app.buildTabExportPayload("graphs");
assert.strictEqual(gPayload.tab, "graphs");
assert.strictEqual(gPayload.data.submode, "dag");
const gMd = app.buildTabExportMarkdown(gPayload);
assert(gMd.includes("SwarmCNS Dashboard Export — graphs"));

const mPayload = app.buildTabExportPayload("module");
assert.strictEqual(mPayload.tab, "module");
assert.strictEqual(mPayload.data.summary.theorems, 2);
console.log("NODE_HELPERS_OK");
'''
    out = _run_node(script)
    assert "NODE_HELPERS_OK" in out


def test_p1_03_node_application_inspector_roles_and_invite_uri_preserved() -> None:
    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const XSS = '<img src=x onerror=alert(9)>';
const byId = new Map();

function makeEl(tag, attrs = {}) {
  const el = {
    tagName: tag.toUpperCase(),
    id: attrs.id || "",
    className: attrs.className || "",
    dataset: { ...(attrs.dataset || {}) },
    attrs: { ...attrs },
    children: [],
    parentNode: null,
    style: {},
    hidden: Boolean(attrs.hidden),
    value: attrs.value || "",
    readOnly: false,
    rows: 0,
    type: attrs.type || "",
    checked: false,
    open: false,
    _html: "",
    _text: "",
    _listeners: new Map(),
    get firstChild() { return this.children[0] || null; },
    get textContent() { return this._text; },
    set textContent(v) { this._text = String(v == null ? "" : v); },
    get innerHTML() { return this._html; },
    set innerHTML(v) {
      this._html = String(v || "");
      this.children = [];
      const re = /<([a-z0-9]+)([^>]*)>/gi;
      let m;
      while ((m = re.exec(this._html)) !== null) {
        const c = makeEl(m[1]);
        const attrText = m[2] || "";
        const attrRe = /\b([a-z0-9-]+)="([^"]*)"/gi;
        let am;
        while ((am = attrRe.exec(attrText)) !== null) {
          c.attrs[am[1]] = am[2];
          if (am[1] === "id") { c.id = am[2]; byId.set(c.id, c); }
          if (am[1] === "class") { c.className = am[2]; }
          if (am[1] === "value") { c.value = am[2]; }
          if (am[1].startsWith("data-")) {
            const camel = am[1].slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
            c.dataset[camel] = am[2];
          }
        }
        c.parentNode = this;
        this.children.push(c);
      }
    },
    setAttribute(k, v) {
      this.attrs[k] = String(v);
      if (k === "id") { this.id = String(v); byId.set(this.id, this); }
      if (k.startsWith("data-")) {
        const camel = k.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
        this.dataset[camel] = String(v);
      }
    },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    insertBefore(c) { return this.appendChild(c); },
    removeChild(c) {
      const idx = this.children.indexOf(c);
      if (idx >= 0) this.children.splice(idx, 1);
      c.parentNode = null;
      return c;
    },
    remove() {},
    contains: () => false,
    addEventListener(t, fn) { if (!this._listeners.has(t)) this._listeners.set(t, []); this._listeners.get(t).push(fn); },
    dispatchEvent(ev) { for (const fn of (this._listeners.get(ev.type) || [])) fn(ev); },
    click() { this.dispatchEvent({ type: "click", target: this, stopPropagation() {} }); },
    showModal() { this.open = true; },
    close() { this.open = false; },
    focus() {},
    scrollIntoView() {},
    getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600, width: 200, height: 80 }; },
    closest(sel) {
      if (sel.includes("[data-copy-text]") && ("copyText" in this.dataset || "data-copy-text" in this.attrs)) return this;
      return null;
    },
    querySelectorAll(sel) {
      const out = [];
      const tagAttrM = sel.match(/^([a-z0-9]+)?\[([a-z0-9-]+)(?:=["']([^"']*)["'])?\]$/i);
      const walk = (n) => {
        for (const c of n.children) {
          const idM = sel.startsWith("#") && c.id === sel.slice(1);
          const clsM = sel.startsWith(".") && String(c.className || "").split(/\s+/).includes(sel.slice(1));
          const tagM = /^[a-z0-9]+$/i.test(sel) && c.tagName === sel.toUpperCase();
          let taM = false;
          if (tagAttrM) {
            const wantTag = tagAttrM[1] ? tagAttrM[1].toUpperCase() : null;
            const attrName = tagAttrM[2];
            const wantVal = tagAttrM[3];
            const hasAttr = attrName in c.attrs || (attrName.startsWith("data-") && attrName.slice(5).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase()) in c.dataset);
            taM = (!wantTag || c.tagName === wantTag) && hasAttr && (wantVal === undefined || String(c.attrs[attrName]) === wantVal);
          }
          if (idM || clsM || tagM || taM) out.push(c);
          walk(c);
        }
      };
      walk(this);
      return out;
    },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    classList: {
      add(c) { const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean)); s.add(c); el.className = Array.from(s).join(" "); },
      remove(c) { const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean)); s.delete(c); el.className = Array.from(s).join(" "); },
      toggle(c, force) {
        const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
        const on = force !== undefined ? Boolean(force) : !s.has(c);
        if (on) s.add(c); else s.delete(c);
        el.className = Array.from(s).join(" ");
        return on;
      },
      contains: (c) => String(el.className || "").split(/\s+/).includes(c),
    },
  };
  if (el.id) byId.set(el.id, el);
  return el;
}

const body = makeEl("body");
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "board"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
  body.appendChild(makeEl("section", { id: `panel-${t}`, className: "tab-panel" }));
}
tabsBar.appendChild(navTabs);
body.appendChild(tabsBar);
for (const id of [
  "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
  "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "inspectorDialog", "inspectorTitle", "inspectorBadges", "inspectorBody", "cmdPalette", "cmdPaletteInput",
  "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap", "exportMenuBtn", "exportDropdown", "toastStack",
  "topInboxBtn", "topInboxUnreadBadge", "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn",
  "portfolioCountBadge", "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner", "tabCollapseAllBtn"
]) {
  if (!byId.has(id)) body.appendChild(makeEl("div", { id }));
}

const postedPayloads = [];
const snap = {
  meta: { repo_id: "r1", repo_name: "Repo 1", counts: { items: 1, epics: 1 }, enabled_modules: [] },
  streams: [{ id: "specs", title: "Specs" }],
  epics: [{ id: "EPIC_001_X", title: "Epic X", stream_id: "specs", status_summary: { total: 1, done: 0 } }],
  items: [{ uid: "EPIC_001_X/S1-01", id: "S1-01", epic_id: "EPIC_001_X", title: "Card 1", status: "todo", effective_status: "ready", item_kind: "card", depends_on: [] }],
  community: { applications_enabled: true, pending_applications: 1, total_applications: 1 },
  board: {
    active_count: 1,
    human_roster: [{ handle: "alice", role: "leader", uid: "u-alice" }],
    messages: [],
    human_attention_items: [],
    unread_human_count: 0,
  },
  decisions: [],
  owner_inbox: [],
  audit: {},
};

const metaTheme = makeEl("meta", { name: "color-scheme", content: "system" });
const ctx = {
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  window: {
    location: { hash: "#board", search: "", pathname: "/" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    addEventListener() {},
    matchMedia: () => ({ matches: false }),
    innerWidth: 1280,
    innerHeight: 800,
    __EOS_SNAPSHOT__: snap,
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {
      writable: true,
      csrf_token: "csrf-1",
      repo_id: "r1",
      applications_api: "/api/board/applications",
    },
  },
  document: {
    body,
    documentElement: makeEl("html"),
    hidden: false,
    activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    querySelector: (s) => (s === 'meta[name="color-scheme"]' ? metaTheme : s === ".tabs-bar" ? tabsBar : s === "main.main" ? body : body.querySelector(s)),
    querySelectorAll: (s) => body.querySelectorAll(s),
    createElement: (t) => makeEl(t),
    addEventListener() {},
  },
  fetch: async (url, opts = {}) => {
    if (String(url).includes("/api/board/applications")) {
      if ((opts.method || "GET") === "POST") {
        postedPayloads.push(JSON.parse(opts.body));
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ok: true,
            result: {
              accepted: true,
              invite: {
                invite_uri: "eos-invite://v1/SINGLE_USE_SECRET_TOKEN",
                ttl_seconds: 600,
              },
              reply_markdown: `Welcome @applicant ${XSS}! Run eos team join eos-invite://v1/SINGLE_USE_SECRET_TOKEN`,
            },
            applications: [],
            snapshot: snap,
          }),
        };
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          enabled: true,
          is_leader: true,
          applications: [{
            application_id: "APP-42",
            github_handle: `applicant${XSS}`,
            role_requested: "member",
            status: "pending",
            ssh_key_fingerprint: "SHA256:abc",
            ssh_pop_verified: true,
            submitted_at: "2026-12-06T12:00:00Z",
          }],
        }),
      };
    }
    return { ok: true, status: 200, json: async () => snap };
  },
  HTMLDialogElement: function () {},
  AbortController,
  URL,
  Blob,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  console,
  Intl,
};
ctx.HTMLDialogElement.prototype = { closedBy: "any" };
ctx.globalThis = ctx;

vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), ctx);

(async () => {
  byId.get("tab-board").click();
  await new Promise((r) => setTimeout(r, 40));
  const openBtn = byId.get("panel-board").querySelector('[data-open-application="APP-42"]');
  assert(openBtn, "Application row button must exist");
  openBtn.click();

  const dlg = byId.get("inspectorDialog");
  assert.strictEqual(dlg.open, true, "Inspector modal must open");
  const inspBody = byId.get("inspectorBody");
  const opts = inspBody.querySelectorAll("option").map((o) => o.attrs.value);
  assert.deepStrictEqual(opts, ["contributor", "member", "observer"], "Role options must match VALID_APPLICATION_ROLES");
  assert(!opts.includes("worker") && !opts.includes("reviewer"), "Invalid roles worker/reviewer must not appear");

  const roleSel = inspBody.querySelector('select[name="role"]');
  roleSel.value = "member";
  byId.get("appAcceptBtn").click();
  await new Promise((r) => setTimeout(r, 40));

  assert.strictEqual(postedPayloads.length, 1);
  assert.strictEqual(postedPayloads[0].action, "accept");
  assert.strictEqual(postedPayloads[0].role, "member");

  // Modal MUST stay open after accept and display invite_uri + reply_markdown via safe DOM nodes
  assert.strictEqual(dlg.open, true, "Inspector modal must NOT close immediately on accept");
  const uriInput = byId.get("appAcceptedInviteUri");
  const replyArea = byId.get("appAcceptedReplyMarkdown");
  const copyUriBtn = byId.get("appCopyInviteUriBtn");
  const copyReplyBtn = byId.get("appCopyReplyBtn");
  const doneBtn = byId.get("appDoneCloseBtn");
  assert(uriInput && uriInput.value === "eos-invite://v1/SINGLE_USE_SECRET_TOKEN", "Single-use invite_uri must be preserved in modal");
  assert(replyArea && replyArea.value.includes("Welcome @applicant") && replyArea.value.includes(XSS), "reply_markdown must be preserved in textarea.value");
  assert(copyUriBtn && copyUriBtn.dataset.copyText === "eos-invite://v1/SINGLE_USE_SECRET_TOKEN");
  assert(copyReplyBtn && copyReplyBtn.dataset.copyText.includes("Welcome @applicant"));
  // Verify safe DOM construction did NOT inject unescaped XSS into inspectorBody children
  assert(!inspBody.innerHTML.includes("<img src=x"), "Accept result must not inject unescaped HTML");

  // Clicking explicit Done/Close closes modal
  doneBtn.click();
  assert.strictEqual(dlg.open, false, "Explicit Done/Close button must close modal");
  console.log("P1_03_INSPECTOR_OK");
})();
'''
    out = _run_node(script)
    assert "P1_03_INSPECTOR_OK" in out


def test_dashboard_latest_epic_picker_skips_standing_ledgers_and_buttons_present():
    """v1.0.6: pickRecentEpicId, Epics status pills, Kanban column manager, and plain-English Chat tooltips."""
    app_js = (FRAMEWORK / "site_assets" / "app.js").read_text(encoding="utf-8")
    styles_css = (FRAMEWORK / "site_assets" / "styles.css").read_text(encoding="utf-8")
    index_html = (FRAMEWORK / "site_assets" / "index.html").read_text(encoding="utf-8")

    # Verify plain-English EOS Assistant header buttons + tooltips
    assert 'id="chatHistoryBtn"' in index_html and ">History</button>" in index_html
    assert 'id="chatNewPhaseBtn"' in index_html and ">New Chat</button>" in index_html
    for chat_btn in ("chatHistoryBtn", "chatNewPhaseBtn", "chatSettingsBtn", "chatCloseBtn"):
        assert re.search(rf'id="{chat_btn}"[^>]*\btitle="[^"]+"', index_html), f"Missing tooltip on #{chat_btn}"

    # Verify all 4 epic-scoped views expose a 1-click Recent Epic jump button and active CSS
    for btn_id in ("pmQuickLatest", "kQuickLatest", "epicQuickLatest", "dagQuickLatest"):
        assert f'id="{btn_id}"' in app_js, f"Missing Recent Epic button #{btn_id} in app.js"
    assert ">Recent Epic</button>" in app_js
    assert ">Recent</button>" in app_js
    assert 'data-epic-status-filter="open"' in app_js
    assert 'data-epic-status-filter="complete"' in app_js
    assert 'data-epic-status-filter="deferred"' in app_js
    assert 'id="kColumnsBtn"' in app_js
    assert 'id="kColumnsMenu"' in app_js
    assert 'data-kcol-drag=' in app_js
    assert '.btn[aria-pressed="true"]' in styles_css
    assert '.epic-status-chips' in styles_css
    assert '.k-cols-menu' in styles_css

    # Extract and functionally execute the real helpers from app.js in Node
    script = r'''
const fs = require("fs");
const assert = require("assert");
const vm = require("vm");
const src = fs.readFileSync("framework/site_assets/app.js", "utf8");

function extractBlock(startMarker, endMarker) {
  const s = src.indexOf(startMarker);
  assert(s !== -1, "Missing marker: " + startMarker);
  const e = src.indexOf(endMarker, s);
  assert(e !== -1, "Missing end marker: " + endMarker);
  return src.slice(s, e);
}

const helpers =
  extractBlock("function naturalCmp(a, b)", "function formatTimestamp(") + "\n" +
  extractBlock("const STANDING_LEDGER_STAGES", "function progressMapNodeColor(") + "\n" +
  extractBlock("function applyKanbanColumnPrefs(", "let _kanbanColsMenuListenersBound") + "\n" +
  "globalThis._out = { isStandingLedgerEpic, pickRecentEpicId, pickLatestEpicId, pickDefaultProgressMapEpic, _normRecencyTs, epicMatchesStatusFilter, applyKanbanColumnPrefs, moveKanbanColumnInOrder, reorderKanbanColumns };";

const ctx = {};
ctx.globalThis = ctx;
vm.runInNewContext(helpers, ctx);
const {
  isStandingLedgerEpic,
  pickRecentEpicId,
  _normRecencyTs,
  epicMatchesStatusFilter,
  applyKanbanColumnPrefs,
  moveKanbanColumnInOrder,
  reorderKanbanColumns,
} = ctx._out;

// 0. Timestamp normalization prevents 'T' vs ' ' ASCII ordering bugs
assert.strictEqual(_normRecencyTs("2026-12-06 19:53") > _normRecencyTs("2026-12-06T08:46:00Z"), true);

// 0b. Epics sidebar status filter pills cover All / Open / Attention / Complete / Deferred accurately
assert.strictEqual(epicMatchesStatusFilter({ health: "active" }, "open"), true);
assert.strictEqual(epicMatchesStatusFilter({ health: "attention" }, "open"), true);
assert.strictEqual(epicMatchesStatusFilter({ health: "todo" }, "open"), true);
assert.strictEqual(epicMatchesStatusFilter({ health: "complete" }, "open"), false);
assert.strictEqual(epicMatchesStatusFilter({ health: "deferred" }, "open"), false);
assert.strictEqual(epicMatchesStatusFilter({ health: "attention" }, "attention"), true);
assert.strictEqual(epicMatchesStatusFilter({ health: "active" }, "attention"), false);
assert.strictEqual(epicMatchesStatusFilter({ health: "complete" }, "complete"), true);
assert.strictEqual(epicMatchesStatusFilter({ health: "deferred" }, "deferred"), true);
assert.strictEqual(epicMatchesStatusFilter({ health: "deferred" }, "all"), true);

// 0c. Kanban column order + hide/show preferences preserve new columns cleanly
const sampleCols = [
  { key: "stream:epics", title: "Epics" },
  { key: "stream:ideas", title: "Ideas" },
  { key: "stream:marketing", title: "Marketing" },
  { key: "stream:new_stream", title: "New Stream" },
];
const prefOut = applyKanbanColumnPrefs(sampleCols, {
  order: ["stream:marketing", "stream:epics", "stream:ideas"],
  hidden: ["stream:ideas"],
});
assert.deepStrictEqual(
  prefOut.orderedCols.map((c) => c.key),
  ["stream:marketing", "stream:epics", "stream:ideas", "stream:new_stream"]
);
assert.deepStrictEqual(
  prefOut.visibleCols.map((c) => c.key),
  ["stream:marketing", "stream:epics", "stream:new_stream"]
);
assert.deepStrictEqual(prefOut.hiddenCols.map((c) => c.key), ["stream:ideas"]);
assert.deepStrictEqual(
  moveKanbanColumnInOrder(["a", "b", "c"], "b", -1),
  ["b", "a", "c"]
);
assert.deepStrictEqual(
  reorderKanbanColumns(["a", "b", "c", "d"], "d", "b"),
  ["a", "d", "b", "c"]
);

// 1. Recently finished out-of-sequence EPIC_074_PRO MUST beat:
//    - newer standing ledgers (EPIC_049_IDE, EPIC_001_CRM)
//    - older untouched open backlog epic (EPIC_053_MKT)
//    - higher-numbered but earlier-finished epic (EPIC_087_SP2)
const epics = [
  { id: "EPIC_049_IDE", epic_num: 49, stream_id: "ideas", updated_at: "2026-12-06 20:38" },
  { id: "EPIC_074_PRO", epic_num: 74, stream_id: "epics", updated_at: "2026-12-06 19:53" },
  { id: "EPIC_001_CRM", epic_num: 1, stream_id: "crm", updated_at: "2026-12-06 17:01" },
  { id: "EPIC_087_SP2", epic_num: 87, stream_id: "epics", updated_at: "2026-12-06T08:46:00Z" },
  { id: "EPIC_053_MKT", epic_num: 53, stream_id: "marketing", updated_at: "2026-12-05 08:27" },
];
const nodes = [
  { epic_id: "EPIC_049_IDE", stage: "IDE", status: "deferred" },
  { epic_id: "EPIC_001_CRM", stage: "CRM", status: "todo" },
  { epic_id: "EPIC_053_MKT", stage: "S53", status: "todo" },
  { epic_id: "EPIC_087_SP2", stage: "S1", status: "done" },
  { epic_id: "EPIC_074_PRO", stage: "S2", status: "done" },
];
assert.strictEqual(isStandingLedgerEpic("EPIC_001_CRM", [nodes[1]], epics[2]), true);
assert.strictEqual(isStandingLedgerEpic("EPIC_049_IDE", [nodes[0]], epics[0]), true);
assert.strictEqual(isStandingLedgerEpic("EPIC_074_PRO", [nodes[4]], epics[1]), false);
assert.strictEqual(pickRecentEpicId(nodes, epics), "EPIC_074_PRO");

// 2. Actively claimed non-ledger epic always beats completed epics
const nodesWithClaimed = [
  ...nodes,
  { epic_id: "EPIC_012_ACT", stage: "S1", status: "in_progress", claimed: true },
];
assert.strictEqual(pickRecentEpicId(nodesWithClaimed, epics), "EPIC_012_ACT");

// 3. Undated / tied timestamps fall back cleanly to highest epic_num
const undatedNodes = [
  { epic_id: "EPIC_010_API", stage: "S1", status: "done" },
  { epic_id: "EPIC_085_AFF", stage: "S2", status: "done" },
];
assert.strictEqual(pickRecentEpicId(undatedNodes, []), "EPIC_085_AFF");

// 4. Ledger-only repo falls back gracefully to the ledger epic
const ledgerOnlyNodes = [
  { epic_id: "EPIC_001_CRM", stage: "CRM", status: "todo" },
];
assert.strictEqual(pickRecentEpicId(ledgerOnlyNodes, [epics[2]]), "EPIC_001_CRM");

console.log("RECENT_EPIC_PICKER_OK");
'''
    out = _run_node(script)
    assert "RECENT_EPIC_PICKER_OK" in out


def _run_node_with_env(script: str, extra_env: dict[str, str] | None = None) -> str:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        ["node", "-e", script],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"Node script failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


def test_v108_s101_recency_et_utc_and_present_first_focus_engine() -> None:
    """S1-01: parseRecencyEpochMs (ET/EST/EDT/Z/offset/naive), pickPresentEpic, pickHighestNumberEpicId, resetRepoFocusState."""
    tz_script = r'''
const assert = require("assert");
const app = require("./framework/site_assets/app.js");

const { parseRecencyEpochMs, pickPresentEpic, pickHighestNumberEpicId, pickRecentEpicId } = app;

// 1. Explicit Z, +/-HH:MM, EST, EDT, and ET offsets match exact UTC epoch ms
const zWinter = Date.parse("2026-12-06T22:05:00Z");
assert.strictEqual(parseRecencyEpochMs("2026-12-06T22:05:00Z"), zWinter);
assert.strictEqual(parseRecencyEpochMs("2026-12-06T17:05:00-05:00"), zWinter);
assert.strictEqual(parseRecencyEpochMs("2026-12-06 17:05 EST"), zWinter);
assert.strictEqual(parseRecencyEpochMs("2026-12-06 17:05 ET"), zWinter);

const zSummer = Date.parse("2026-07-15T22:00:00Z");
assert.strictEqual(parseRecencyEpochMs("2026-07-15T22:00:00Z"), zSummer);
assert.strictEqual(parseRecencyEpochMs("2026-07-15 18:00 EDT"), zSummer);
assert.strictEqual(parseRecencyEpochMs("2026-07-15 18:00 ET"), zSummer);

// 2. Zero 5-hour ET/UTC inversion under both local TZ and TZ=UTC
assert(parseRecencyEpochMs("2026-12-06 18:00 ET") > parseRecencyEpochMs("2026-12-06T20:00:00Z"), "18:00 ET (23:00Z) > 20:00Z");
assert(parseRecencyEpochMs("2026-12-06 14:00 ET") < parseRecencyEpochMs("2026-12-06T20:00:00Z"), "14:00 ET (19:00Z) < 20:00Z");

// 3. Naive YYYY-MM-DD HH:MM parses as local time matching new Date(y, m-1, d, h, min, s)
const expectedNaive = new Date(2026, 11, 6, 17, 5, 0).getTime();
assert.strictEqual(parseRecencyEpochMs("2026-12-06 17:05"), expectedNaive);

// 4. pickPresentEpic: active beats idle, standing ledger excluded unless ledger-only, requireCards guard
const epics = [
  { id: "EPIC_001_CRM", epic_num: 1, stream_id: "crm", updated_at: "2026-12-07 10:00 ET" },
  { id: "EPIC_050_OLD", epic_num: 50, stream_id: "epics", updated_at: "2026-12-06T12:00:00Z" },
  { id: "EPIC_060_REC", epic_num: 60, stream_id: "epics", updated_at: "2026-12-06 18:00 ET" },
  { id: "EPIC_099_NEW", epic_num: 99, stream_id: "epics", updated_at: "2026-12-07 11:00 ET" },
];
const nodes = [
  { epic_id: "EPIC_001_CRM", stage: "CRM", status: "todo", updated_at: "2026-12-07 10:00 ET" },
  { epic_id: "EPIC_050_OLD", stage: "S1", status: "done", updated_at: "2026-12-06T12:00:00Z" },
  { epic_id: "EPIC_060_REC", stage: "S1", status: "done", updated_at: "2026-12-06 18:00 ET" },
  // EPIC_099_NEW intentionally has 0 cards
];
const cardedIdle = pickPresentEpic(nodes, epics, { requireCards: true });
assert.strictEqual(cardedIdle.epicId, "EPIC_060_REC");
assert.strictEqual(cardedIdle.mode, "recent");
assert.strictEqual(pickRecentEpicId(nodes, epics, { requireCards: true }), "EPIC_060_REC");

const uncardedPresent = pickPresentEpic(nodes, epics, { requireCards: false });
assert.strictEqual(uncardedPresent.epicId, "EPIC_099_NEW");
assert.strictEqual(uncardedPresent.mode, "recent");

assert.strictEqual(pickHighestNumberEpicId(nodes, epics, { requireCards: true }), "EPIC_060_REC");
assert.strictEqual(pickHighestNumberEpicId(nodes, epics, { requireCards: false }), "EPIC_099_NEW");

// Active card on lower-numbered epic beats newer idle/done epic
const nodesActive = [
  ...nodes,
  { epic_id: "EPIC_050_OLD", stage: "S2", status: "in_progress", claimed: true, updated_at: "2026-12-06T13:00:00Z" },
];
const activePick = pickPresentEpic(nodesActive, epics, { requireCards: true });
assert.strictEqual(activePick.epicId, "EPIC_050_OLD");
assert.strictEqual(activePick.mode, "active");

// Ledger-only repo falls back to standing ledger cleanly
const ledgerOnly = pickPresentEpic(
  [{ epic_id: "EPIC_001_CRM", stage: "CRM", status: "todo" }],
  [epics[0]],
  { requireCards: true }
);
assert.strictEqual(ledgerOnly.epicId, "EPIC_001_CRM");

// Populated standing ledger + single 0-card non-ledger epic with requireCards: true falls back to populated ledger
const ledgerPlusUncarded = pickPresentEpic(
  [{ epic_id: "EPIC_001_CRM", stage: "CRM", status: "todo", updated_at: "2026-12-07 10:00 ET" }],
  [epics[0], epics[3]],
  { requireCards: true }
);
assert.strictEqual(ledgerPlusUncarded.epicId, "EPIC_001_CRM");

console.log("S101_TZ_AND_PRESENT_OK");
'''
    out_local = _run_node(tz_script)
    assert "S101_TZ_AND_PRESENT_OK" in out_local

    out_utc = _run_node_with_env(tz_script, {"TZ": "UTC"})
    assert "S101_TZ_AND_PRESENT_OK" in out_utc

    # Verify resetRepoFocusState resets auto-follow & selected epic state on repo switch
    reset_script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const src = fs.readFileSync("framework/site_assets/app.js", "utf8");
const stateBlockStart = src.indexOf("const state = {");
const stateBlockEnd = src.indexOf("  // --- Perf-3 Indexes", stateBlockStart);
const resetStart = src.indexOf("function resetRepoFocusState()");
const resetEnd = src.indexOf("function navigateToRepo(", resetStart);

const snippet =
  src.slice(stateBlockStart, stateBlockEnd) + "\n" +
  src.slice(resetStart, resetEnd) + "\n" +
  "globalThis._test = { state, resetRepoFocusState };";

const ctx = { localStorage: { getItem: () => null } };
ctx.globalThis = ctx;
vm.runInNewContext(snippet, ctx);
const { state, resetRepoFocusState } = ctx._test;

assert.strictEqual(state.progressMapAutoFollow, true);
assert.strictEqual(state.dagAutoFollow, true);
assert.strictEqual(state.epicsAutoFollow, true);

state.progressMapAutoFollow = false;
state.dagAutoFollow = false;
state.epicsAutoFollow = false;
state.progressMapEpic = "EPIC_001_OLD";
state.dagEpic = "EPIC_001_OLD";
state.selectedEpicId = "EPIC_001_OLD";

resetRepoFocusState();
assert.strictEqual(state.progressMapAutoFollow, true);
assert.strictEqual(state.dagAutoFollow, true);
assert.strictEqual(state.epicsAutoFollow, true);
assert.strictEqual(state.progressMapEpic, null);
assert.strictEqual(state.dagEpic, null);
assert.strictEqual(state.selectedEpicId, null);

console.log("S101_RESET_FOCUS_OK");
'''
    out_reset = _run_node(reset_script)
    assert "S101_RESET_FOCUS_OK" in out_reset


def test_v108_s102_progress_map_present_first_gantt_now_and_jump_btn() -> None:
    """S1-02: Subway/Grid Present-First ordering, Gantt active/recent top + unscheduled bottom + Now line, #pmJumpNowBtn."""
    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const app = require("./framework/site_assets/app.js");

const epics = [
  { id: "EPIC_001_CRM", epic_num: 1, title: "CRM Ledger", stream_id: "crm", updated_at: "2026-12-07T12:00:00Z" },
  { id: "EPIC_010_DONE", epic_num: 10, title: "Older Done", stream_id: "epics", updated_at: "2026-12-05T10:00:00Z" },
  { id: "EPIC_020_ACT", epic_num: 20, title: "Active Epic", stream_id: "epics", updated_at: "2026-12-07T09:00:00Z" },
  { id: "EPIC_030_REC", epic_num: 30, title: "Highest Recent", stream_id: "epics", updated_at: "2026-12-07T10:00:00Z" },
];
const nodes = [
  { uid: "EPIC_001_CRM/CRM-01", id: "CRM-01", epic_id: "EPIC_001_CRM", stage: "CRM", title: "Contact", status: "todo", effective_status: "todo", updated_at: "2026-12-07T12:00:00Z", depth: 0 },
  { uid: "EPIC_010_DONE/S1-01", id: "S1-01", epic_id: "EPIC_010_DONE", stage: "S1", title: "Old Task", status: "done", effective_status: "done", created_at: "2026-12-05T08:00:00Z", updated_at: "2026-12-05T10:00:00Z", completed_at: "2026-12-05T10:00:00Z", depth: 0 },
  { uid: "EPIC_020_ACT/S1-01", id: "S1-01", epic_id: "EPIC_020_ACT", stage: "S1", title: "Live Task", status: "in_progress", effective_status: "claimed", claimed: true, created_at: "2026-12-07T08:00:00Z", updated_at: "2026-12-07T09:00:00Z", depth: 0 },
  { uid: "EPIC_030_REC/S1-01", id: "S1-01", epic_id: "EPIC_030_REC", stage: "S1", title: "Recent Done", status: "done", effective_status: "done", created_at: "2026-12-07T07:00:00Z", updated_at: "2026-12-07T10:00:00Z", completed_at: "2026-12-07T10:00:00Z", depth: 0 },
  { uid: "EPIC_010_DONE/S1-02", id: "S1-02", epic_id: "EPIC_010_DONE", stage: "S1", title: "Undated Task", status: "todo", effective_status: "ready", depth: 1 },
];

// 1. Subway & Completion Grid: Active first with data-pm-present="true", non-ledger descending, ledger at bottom
const subwaySvg = app.buildSubwayMapSvgString(nodes, [], { epics });
assert(subwaySvg.includes('data-pm-present="true"'), "Subway map must mark present lane");
const swActIdx = subwaySvg.indexOf('data-pm-epic="EPIC_020_ACT"');
const swRecIdx = subwaySvg.indexOf('data-pm-epic="EPIC_030_REC"');
const swOldIdx = subwaySvg.indexOf('data-pm-epic="EPIC_010_DONE"');
const swCrmIdx = subwaySvg.indexOf('data-pm-epic="EPIC_001_CRM"');
assert(swActIdx !== -1 && swRecIdx !== -1 && swOldIdx !== -1 && swCrmIdx !== -1);
assert(swActIdx < swRecIdx && swRecIdx < swOldIdx && swOldIdx < swCrmIdx, "Subway order: Active -> Highest Non-Ledger -> Older -> Standing Ledger");
const presentLaneChunk = subwaySvg.slice(Math.max(0, swActIdx - 80), swActIdx + 80);
assert(presentLaneChunk.includes('data-pm-present="true"'), "Active lane must carry data-pm-present=true");

const gridSvg = app.buildCompletionGridSvgString(nodes, epics, {});
const grActIdx = gridSvg.indexOf('data-pm-epic="EPIC_020_ACT"');
const grRecIdx = gridSvg.indexOf('data-pm-epic="EPIC_030_REC"');
const grOldIdx = gridSvg.indexOf('data-pm-epic="EPIC_010_DONE"');
const grCrmIdx = gridSvg.indexOf('data-pm-epic="EPIC_001_CRM"');
assert(grActIdx < grRecIdx && grRecIdx < grOldIdx && grOldIdx < grCrmIdx, "Completion Grid order: Active -> Highest Non-Ledger -> Older -> Standing Ledger");
assert(gridSvg.includes('data-pm-present="true"'));

// 2. Gantt Timeline: active/recent top, Unscheduled at bottom, data-gantt-now="true", data-pm-present="true"
const ganttSvg = app.buildGanttTimelineSvgString(nodes, [], { nowMs: Date.parse("2026-12-07T11:00:00Z") });
assert(ganttSvg.includes('data-gantt-now="true"'), "Gantt must render Now hairline with data-gantt-now=true");
assert(ganttSvg.includes('data-pm-present="true"'), "Gantt must mark top present row");
const gActIdx = ganttSvg.indexOf("Live Task");
const gRecIdx = ganttSvg.indexOf("Recent Done");
const gOldIdx = ganttSvg.indexOf("Old Task");
const gUnsIdx = ganttSvg.indexOf("Unscheduled (no timestamps)");
assert(gActIdx !== -1 && gRecIdx !== -1 && gOldIdx !== -1 && gUnsIdx !== -1);
assert(gActIdx < gRecIdx && gRecIdx < gOldIdx && gOldIdx < gUnsIdx, "Gantt order: Active -> Most Recent -> Older -> Unscheduled");

// 3. renderProgressMap toolbar renders #pmJumpNowBtn, #pmQuickLatest (Active Epic), and #pmQuickHighest (Latest #)
const appSrc = fs.readFileSync("framework/site_assets/app.js", "utf8");
assert(appSrc.includes('id="pmJumpNowBtn"'), "app.js must define #pmJumpNowBtn");
assert(appSrc.includes('data-pm-jump-now="true"'), "app.js must tag #pmJumpNowBtn with data-pm-jump-now=true");
assert(appSrc.includes('id="pmQuickHighest"'), "app.js must define #pmQuickHighest");

console.log("S102_PROGRESS_MAP_OK");
'''
    out = _run_node(script)
    assert "S102_PROGRESS_MAP_OK" in out


def test_v108_s201_kanban_recently_added_and_pill_truncation() -> None:
    """S2-01: buildKanbanRecentlyAddedColumn newest-first, disabled virtual drag, pill tooltips & truncation CSS."""
    css_text = (FRAMEWORK / "site_assets" / "styles.css").read_text(encoding="utf-8")
    assert "\n.k-card {" in css_text
    k_card_start = css_text.index("\n.k-card {")
    k_card_rule = css_text[k_card_start:css_text.index("}", k_card_start) + 1]
    assert "flex-shrink: 0" in k_card_rule, ".k-card must set flex-shrink: 0 so overflow:hidden never squishes cards vertically"
    assert ".k-card .pill" in css_text
    pill_rule = css_text[css_text.index(".k-card .pill"):css_text.index("}", css_text.index(".k-card .pill")) + 1]
    for prop in ("max-width: 100%", "overflow: hidden", "text-overflow: ellipsis", "white-space: nowrap"):
        assert prop in pill_rule, f"Missing {prop!r} in .k-card .pill rule"

    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const sandbox = {
  window: { __EOS_RUNTIME__: { writable: true } },
  Intl,
  URLSearchParams,
  Map,
  Set,
  Array,
  Object,
  Number,
  String,
  Boolean,
  Math,
  Date,
  RegExp,
  JSON,
  Error,
  module: { exports: {} },
};
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

const nowMs = Date.parse("2026-12-07T12:00:00Z");
const items = [
  { uid: "E1/S1-01", id: "S1-01", epic_id: "E1", epic_num: 1, title: "Older ET", item_kind: "card", status: "todo", effective_status: "ready", created_at: "2026-12-06 10:00 ET" },
  { uid: "E2/S1-02", id: "S1-02", epic_id: "E2", epic_num: 2, title: "Newest UTC", item_kind: "card", status: "todo", effective_status: "ready", created_at: "2026-12-07T11:30:00Z", tags: ["very-long-tag-name-for-ellipsis"], awaiting: "owner_review", org: "Acme Corp Very Long Org Name" },
  { uid: "E1/S1-03", id: "S1-03", epic_id: "E1", epic_num: 1, title: "Middle ET", item_kind: "card", status: "done", effective_status: "done", created_at: "2026-12-07 05:00 ET" },
];

const col = app.buildKanbanRecentlyAddedColumn(items, nowMs);
assert.strictEqual(col.key, "virtual:recently_added");
assert.strictEqual(col.title, "Recently Added");
assert.strictEqual(col.isVirtual, true);
assert.deepStrictEqual(col.items.map((i) => i.id), ["S1-02", "S1-03", "S1-01"]);

// Normal stream card IS draggable in writable mode
const normalCardHtml = app.renderKanbanCard(items[1], new Set(), { disablePriorityDrag: false });
assert(normalCardHtml.includes('draggable="true"'), "Normal stream card must be draggable in writable mode");

// Virtual lane disables priority drag while preserving card metadata & pill title tooltips
const virtualCardHtml = app.renderKanbanCard(items[1], new Set(), { disablePriorityDrag: true });
assert(!virtualCardHtml.includes('draggable="true"'), "Virtual Recently Added card must not be draggable");
assert(virtualCardHtml.includes('data-drag-disabled="1"'));
assert(virtualCardHtml.includes("Priority drag disabled in virtual Recently Added lane"));
assert(virtualCardHtml.includes('title="S1-02"'));
assert(virtualCardHtml.includes('title="E2"'));
assert(virtualCardHtml.includes('title="Awaiting owner_review"'));
assert(virtualCardHtml.includes('title="Acme Corp Very Long Org Name"'));
assert(virtualCardHtml.includes('title="#very-long-tag-name-for-ellipsis"'));

console.log("S201_RECENTLY_ADDED_OK");
'''
    out = _run_node(script)
    assert "S201_RECENTLY_ADDED_OK" in out


def test_v108_s203_custom_stream_manager_helpers_guards_and_modals() -> None:
    """S2-03: stream helpers, + New Stream gating, Hide-only built-in/virtual guard, Delete/Reassign modal."""
    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const app = require("./framework/site_assets/app.js");

// 1. Unit assertions on exported helpers
assert.strictEqual(app.slugifyStreamId("Partner Ops & Research!"), "partner-ops-research");
assert.strictEqual(app.slugifyStreamId("123 Ops"), "s-123-ops");
assert(app.slugifyStreamId("a".repeat(60)).length <= 32);

assert.strictEqual(app.isStreamDeletable({ id: "epics", custom: false, deletable: false }), false);
assert.strictEqual(app.isStreamDeletable({ id: "epics", custom: true, deletable: false }), false);
assert.strictEqual(app.isStreamDeletable({ id: "partner-ops", custom: true, deletable: true }), true);
assert.strictEqual(app.isStreamDeletable(null), false);

const streams = [
  { id: "epics", title: "Build Epics", kind: "epics_dir", color: "#2563eb", custom: false, deletable: false, item_count: 2 },
  { id: "partner-ops", title: "Partner Ops", kind: "cns_epics", color: "#7c3aed", custom: true, deletable: true, item_count: 2 },
  { id: "lab-notes", title: "Lab Notes", kind: "markdown_dir", color: "#059669", custom: true, deletable: true, item_count: 1 },
  { id: "alpha-work", title: "Alpha Work", kind: "epic_stream", color: "#d97706", custom: true, deletable: true, item_count: 0 },
];
const epics = [
  { id: "EPIC_001_APP", title: "App Core", stream_id: "epics", status_summary: { total: 1, done: 0 } },
  { id: "EPIC_001_PRT", title: "Partner Ops", stream_id: "partner-ops", status_summary: { total: 1, done: 0 } },
  { id: "EPIC_001_ALP", title: "Alpha Work", stream_id: "alpha-work", status_summary: { total: 0, done: 0 } },
];
const targets = app.getEligibleReassignTargetStreams(streams, epics, "partner-ops");
assert.deepStrictEqual(targets.map((t) => t.id), ["epics", "alpha-work"]);

const delStats = app.countStreamCardsForDelete(streams[1], [
  { id: "S1-01", stream_id: "partner-ops", item_kind: "card", status: "todo" },
  { id: "S1-02", stream_id: "partner-ops", item_kind: "card", status: "in_progress", claimed: true, claimed_by: "agent-a" },
]);
assert.strictEqual(delStats.cardCount, 2);
assert.strictEqual(delStats.activeCards.length, 1);
assert.strictEqual(delStats.activeCards[0].id, "S1-02");

// 2. DOM integration: + New Stream gating, Hide-only guard on built-in/virtual, and modal rendering
function runDomTest(writable) {
  const byId = new Map();
  function makeClassList(el) {
    const getSet = () => new Set(String(el.className || "").split(/\s+/).filter(Boolean));
    return {
      add: (...c) => { const s = getSet(); c.forEach((x) => s.add(x)); el.className = Array.from(s).join(" "); },
      remove: (...c) => { const s = getSet(); c.forEach((x) => s.delete(x)); el.className = Array.from(s).join(" "); },
      toggle: (c, force) => {
        const s = getSet();
        const on = force !== undefined ? Boolean(force) : !s.has(c);
        if (on) s.add(c); else s.delete(c);
        el.className = Array.from(s).join(" ");
        return on;
      },
      contains: (c) => getSet().has(c),
    };
  }
  const makeEl = (tag, attrs = {}) => {
    const el = {
      tagName: tag.toUpperCase(),
      id: attrs.id || "",
      className: attrs.className || "",
      attrs: { ...attrs },
      dataset: { ...(attrs.dataset || {}) },
      children: [],
      parentNode: null,
      style: {},
      hidden: Boolean(attrs.hidden),
      open: false,
      value: attrs.value || "",
      checked: Boolean(attrs.checked),
      _html: "",
      _text: "",
      _listeners: new Map(),
      get innerHTML() { return this._html; },
      set innerHTML(v) {
        this._html = String(v || "");
        this.children = [];
        const re = /<([a-z0-9]+)([^>]*)>/gi;
        let m;
        while ((m = re.exec(this._html)) !== null) {
          const idM = (m[2] || "").match(/\bid="([^"]+)"/);
          if (idM) {
            const child = makeEl(m[1], { id: idM[1] });
            child.parentNode = this;
            this.children.push(child);
            byId.set(idM[1], child);
          }
        }
      },
      get textContent() { return this._text; },
      set textContent(v) { this._text = String(v == null ? "" : v); },
      setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") { this.id = String(v); byId.set(this.id, this); } },
      getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
      appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
      remove() {
        if (this.parentNode) {
          this.parentNode.children = this.parentNode.children.filter((x) => x !== this);
          this.parentNode = null;
        }
        if (this.id) byId.delete(this.id);
      },
      insertBefore(c, ref) {
        c.parentNode = this;
        const idx = this.children.indexOf(ref);
        if (idx >= 0) this.children.splice(idx, 0, c);
        else this.children.push(c);
        if (c.id) byId.set(c.id, c);
        return c;
      },
      addEventListener(t, fn) { if (!this._listeners.has(t)) this._listeners.set(t, []); this._listeners.get(t).push(fn); },
      showModal() { this.open = true; },
      close() { this.open = false; },
      focus() {},
      scrollIntoView() {},
      closest() { return null; },
      querySelectorAll() { return []; },
      querySelector() { return null; },
      getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600 }; },
    };
    el.classList = makeClassList(el);
    if (el.id) byId.set(el.id, el);
    return el;
  };
  const root = makeEl("html");
  const body = makeEl("body");
  root.appendChild(body);
  const metaTheme = makeEl("meta", { name: "color-scheme", content: "system" });
  const tabsBar = makeEl("div", { className: "tabs-bar" });
  const navTabs = makeEl("nav", { className: "tabs" });
  for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
    navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
  }
  navTabs.appendChild(makeEl("button", { id: "tab-board", className: "tab-btn", dataset: { tab: "board" }, hidden: true }));
  tabsBar.appendChild(navTabs);
  tabsBar.appendChild(makeEl("button", { id: "tabCollapseAllBtn" }));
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
    if (!byId.has(id)) body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
  }

  const store = new Map();
  const win = {
    location: { hash: "#kanban", search: "", pathname: "/" },
    history: { replaceState() {} },
    localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: {
      meta: { repo_id: "r1", repo_name: "Repo 1", counts: {} },
      streams,
      epics,
      items: [
        { uid: "EPIC_001_PRT/S1-01", id: "S1-01", epic_id: "EPIC_001_PRT", stream_id: "partner-ops", item_kind: "card", title: "Move me", status: "todo", effective_status: "ready" },
      ],
      decisions: [],
      owner_inbox: [],
      dag: { nodes: [], edges: [] },
      knowledge: { nodes: [], edges: [] },
      audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
    },
    __EOS_RUNTIME__: {
      writable,
      csrf_token: "tok",
      stream_create_api: writable ? "/api/stream/create" : null,
      stream_delete_api: writable ? "/api/stream/delete" : null,
    },
    addEventListener() {},
  };
  const doc = {
    body,
    documentElement: root,
    hidden: false,
    activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => {
      if (sel === 'meta[name="color-scheme"]') return metaTheme;
      if (sel === ".tabs-bar") return tabsBar;
      if (sel === "main.main") return mainEl;
      return null;
    },
    querySelectorAll: () => [],
    addEventListener() {},
  };
  const sandbox = {
    window: win,
    document: doc,
    localStorage: win.localStorage,
    history: win.history,
    HTMLDialogElement: function () {},
    AbortController,
    ResizeObserver: class { observe() {} disconnect() {} },
    URL,
    Blob,
    URLSearchParams,
    Intl,
    Map,
    Set,
    Array,
    Object,
    Number,
    String,
    Boolean,
    Math,
    Date,
    RegExp,
    JSON,
    Promise,
    Error,
    setTimeout,
    clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    requestAnimationFrame: () => 1,
    cancelAnimationFrame: () => {},
    console,
    module: { exports: {} },
  };
  sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
  const mod = sandbox.module.exports;
  mod.renderKanban();
  return { html: byId.get("panel-kanban").innerHTML, mod, byId };
}

const ro = runDomTest(false);
assert(!ro.html.includes('id="kNewStreamBtn"'), "Read-only Kanban must NOT render + New Stream button");
assert(!ro.html.includes('data-stream-delete='), "Read-only Kanban must NOT render Delete stream buttons");

const rw = runDomTest(true);
assert(rw.html.includes('id="kNewStreamBtn"'), "Writable Kanban must render #kNewStreamBtn");
assert(rw.html.includes('id="kColsNewStreamBtn"'), "Writable Kanban Columns menu must render #kColsNewStreamBtn");
assert(rw.html.includes('data-stream-delete="partner-ops"'), "Custom deletable stream must expose delete button");
assert(!rw.html.includes('data-stream-delete="epics"'), "Built-in epics stream must NEVER expose delete button");
assert(!rw.html.includes('data-stream-delete="virtual:recently_added"'), "Virtual column must NEVER expose delete button");
assert(rw.html.includes("Default stream — use Hide instead"), "Built-in stream must show Hide-only guard");
assert(rw.html.includes("Virtual column — use Hide instead"), "Virtual column must show Hide-only guard");

rw.mod.openCreateStreamModal();
const createBody = rw.byId.get("streamModalBody").innerHTML;
assert(createBody.includes('id="createStreamForm"'));
assert(createBody.includes('id="smSlugPreview"'));
assert(createBody.includes('id="smPrivateChk"'));

rw.mod.openDeleteStreamModal("partner-ops");
const delNonEmptyBody = rw.byId.get("streamModalBody").innerHTML;
assert(delNonEmptyBody.includes('id="deleteStreamForm"'));
assert(delNonEmptyBody.includes('value="reassign"'));
assert(delNonEmptyBody.includes('id="smTargetStreamSel"'));
assert(delNonEmptyBody.includes('value="archive_config_only"'));

rw.mod.openDeleteStreamModal("alpha-work");
const delEmptyBody = rw.byId.get("streamModalBody").innerHTML;
assert(delEmptyBody.includes("Delete empty custom stream"));
assert(delEmptyBody.includes('id="smDeleteSubmitBtn"'));

console.log("S203_STREAM_MANAGER_OK");
'''
    out = _run_node(script)
    assert "S203_STREAM_MANAGER_OK" in out


def test_v108_s301_chat_fab_markup_non_occlusion_css_and_persistence() -> None:
    """S3-01: #chatFabBtn markup, zero-occlusion CSS rules, .toast-stack offset, cns_chat_fab_hidden persistence."""
    index_html = (FRAMEWORK / "site_assets" / "index.html").read_text(encoding="utf-8")
    styles_css = (FRAMEWORK / "site_assets" / "styles.css").read_text(encoding="utf-8")

    assert 'id="chatFabWrap"' in index_html
    assert 'id="chatFabBtn"' in index_html
    assert 'id="chatFabHideBtn"' in index_html
    assert 'aria-controls="chatDrawer"' in index_html

    for needle in (
        ".chat-fab-wrap",
        ".chat-fab",
        "padding-bottom: 84px;",
        "scroll-padding-bottom: 96px;",
        "bottom: 80px;",
        "top: 12px;",
        ".modules-dropdown:not([hidden])",
        "body:has(#chatDrawer:not([hidden]), dialog[open], .k-cols-menu:not([hidden]), .export-dropdown:not([hidden]), .modules-dropdown:not([hidden])",
    ):
        assert needle in styles_css, f"Missing S3-01 non-occlusion CSS rule: {needle!r}"

    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const byId = new Map();
const makeEl = (tag, attrs = {}) => {
  const el = {
    tagName: tag.toUpperCase(),
    id: attrs.id || "",
    className: attrs.className || "",
    hidden: Boolean(attrs.hidden),
    attrs: { ...attrs },
    dataset: { ...(attrs.dataset || {}) },
    children: [],
    style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") { this.id = String(v); byId.set(this.id, this); } },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    remove() {
      if (this.parentNode) {
        this.parentNode.children = this.parentNode.children.filter((x) => x !== this);
        this.parentNode = null;
      }
      if (this.id) byId.delete(this.id);
    },
    addEventListener() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
  };
  if (el.id) byId.set(el.id, el);
  return el;
};

const root = makeEl("html");
const body = makeEl("body");
const metaTheme = makeEl("meta", { name: "color-scheme", content: "system" });
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
}
navTabs.appendChild(makeEl("button", { id: "tab-board", className: "tab-btn", dataset: { tab: "board" }, hidden: true }));
tabsBar.appendChild(navTabs);
tabsBar.appendChild(makeEl("button", { id: "tabCollapseAllBtn" }));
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
  if (!byId.has(id)) body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
}

const chatFabWrap = byId.get("chatFabWrap");
const chatFabBtn = byId.get("chatFabBtn");
const chatToggleBtn = byId.get("chatToggleBtn");

const store = new Map([["cns_chat_fab_hidden", "1"]]);
const win = {
  location: { hash: "#overview", search: "", pathname: "/" },
  history: { replaceState() {} },
  localStorage: {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  __EOS_SNAPSHOT__: {
    meta: { repo_id: "r1", repo_name: "Repo 1", counts: {} },
    streams: [],
    epics: [],
    items: [],
    decisions: [],
    owner_inbox: [],
    dag: { nodes: [], edges: [] },
    knowledge: { nodes: [], edges: [] },
    audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
  },
  __EOS_RUNTIME__: { writable: false },
  addEventListener() {},
};
const sandbox = {
  window: win,
  document: {
    body,
    documentElement: root,
    hidden: false,
    activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => (sel === 'meta[name="color-scheme"]' ? metaTheme : sel === ".tabs-bar" ? tabsBar : sel === "main.main" ? mainEl : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  localStorage: win.localStorage,
  history: win.history,
  HTMLDialogElement: function () {},
  AbortController,
  ResizeObserver: class { observe() {} disconnect() {} },
  URL,
  Blob,
  URLSearchParams,
  Intl,
  Map,
  Set,
  Array,
  Object,
  Number,
  String,
  Boolean,
  Math,
  Date,
  RegExp,
  JSON,
  Error,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  requestAnimationFrame: () => 1,
  cancelAnimationFrame: () => {},
  console,
  module: { exports: {} },
};
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const mod = sandbox.module.exports;

// Initialized from localStorage("cns_chat_fab_hidden") === "1"
assert.strictEqual(mod.isChatFabHidden(), true);
assert.strictEqual(chatFabWrap.hidden, true);
assert.strictEqual(chatFabBtn.hidden, true);

mod.setChatFabHidden(false);
assert.strictEqual(mod.isChatFabHidden(), false);
assert.strictEqual(store.has("cns_chat_fab_hidden"), false);
assert.strictEqual(chatFabWrap.hidden, false);
assert.strictEqual(chatFabBtn.hidden, false);
assert.strictEqual(chatToggleBtn.getAttribute("aria-expanded"), "false");

mod.setChatFabHidden(true);
assert.strictEqual(store.get("cns_chat_fab_hidden"), "1");
assert.strictEqual(chatFabWrap.hidden, true);
assert.strictEqual(chatFabBtn.hidden, true);

console.log("S301_CHAT_FAB_OK");
'''
    out = _run_node(script)
    assert "S301_CHAT_FAB_OK" in out
