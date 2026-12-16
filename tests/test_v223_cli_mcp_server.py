"""End-to-end tests for SwarmCNS v2.2.3 wiring:
- CLI: `cns ambient` and `cns openapi` subcommands (`framework/epic.py`)
- MCP: `cns_ambient_status`, `cns_ambient_conflict_resolve`, `cns_openapi_list`, `cns_openapi_call` + profile boundaries (`framework/cns_mcp.py`)
- Dashboard HTTP API: GET `/api/ambient/status`, POST `/api/ambient/resolve`, GET `/api/openapi/specs` (`framework/cns_site.py`)
- Trust/Packaging/Extensions sync + `cns_factory.py` Bearer prose regex polish
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_ambient  # noqa: E402
import cns_config  # noqa: E402
import cns_extensions  # noqa: E402
import cns_factory  # noqa: E402
import cns_llm_router  # noqa: E402
import cns_mcp  # noqa: E402
import cns_openapi  # noqa: E402
import cns_site  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    epic_mod.clear_path_caches()
    return fake_home


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)


def _init_repo(tmp_path: Path, name: str = "v223_repo", *, with_epic: bool = True) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / "README.md").write_text("# v223 test\n", encoding="utf-8")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("X = 1\n", encoding="utf-8")
    if with_epic:
        install_mod.install(repo, with_starter=True)
        epic_mod.init_epic(repo / "specs" / "EPIC_001_TST", "EPIC_001_TST", "Test Epic", light=True)
    else:
        (repo / ".cns-board").mkdir(parents=True, exist_ok=True)
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _run_cli(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    rc = epic_mod.main(argv)
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _call_mcp(server: cns_mcp.EosMcpServer, name: str, args: dict[str, Any] | None = None) -> tuple[bool, dict[str, Any]]:
    resp = server.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args or {}}}
    )
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res.get("isError")), payload


def _dispatch_site(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host_header: str = "127.0.0.1:8765",
) -> tuple[int, Any]:
    req_hdrs: dict[str, str] = {"Host": host_header}
    body_bytes = b""
    if body_json is not None:
        body_bytes = json.dumps(body_json).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(body_bytes))
    if headers:
        req_hdrs.update(headers)

    class _FakeSocket:
        def __init__(self, req: bytes) -> None:
            self._in = io.BytesIO(req)
            self._out = io.BytesIO()

        def makefile(self, mode: str, *args: Any, **kwargs: Any) -> Any:
            return self._in if "r" in mode else self._out

        def sendall(self, data: bytes) -> None:
            self._out.write(data)

        def close(self) -> None:
            return None

    req_lines = [f"{method} {path} HTTP/1.1", *(f"{k}: {v}" for k, v in req_hdrs.items()), ""]
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + body_bytes
    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
    resp_raw = fake_sock._out.getvalue()
    head, _, body = resp_raw.partition(b"\r\n\r\n")
    status_code = int(head.splitlines()[0].decode("ascii").split()[1])
    text = body.decode("utf-8", errors="replace")
    try:
        return status_code, json.loads(text)
    except json.JSONDecodeError:
        return status_code, text


def _write_loopback_spec(repo: Path, port: int, filename: str = "local_api.yaml") -> Path:
    spec = {
        "openapi": "3.0.3",
        "info": {"title": "Local Test API", "version": "1.0.0"},
        "servers": [{"url": f"http://127.0.0.1:{port}"}],
        "paths": {
            "/items": {
                "get": {
                    "operationId": "list_items",
                    "summary": "List items",
                    "responses": {"200": {"description": "OK"}},
                },
                "post": {
                    "operationId": "create_item",
                    "summary": "Create item",
                    "requestBody": {"required": True, "content": {"application/json": {"schema": {"type": "object"}}}},
                    "responses": {"201": {"description": "Created"}},
                },
            },
            "/items/{item_id}": {
                "delete": {
                    "operationId": "delete_item",
                    "summary": "Delete item",
                    "parameters": [{"name": "item_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Deleted"}},
                }
            },
        },
    }
    out = repo / filename
    out.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    return out


def _install_inprocess_loopback(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    class _FakeResp:
        def __init__(self, status: int, body: dict[str, Any]) -> None:
            self.status = status
            self.headers = {"Content-Type": "application/json"}
            self._raw = json.dumps(body).encode("utf-8")

        def read(self, n: int = -1) -> bytes:
            return self._raw if n < 0 else self._raw[:n]

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    class _FakeOpener:
        def open(self, req: Any, timeout: float = 15.0) -> _FakeResp:
            method = str(req.get_method() or "GET").upper()
            url = str(req.full_url)
            hdrs = dict(req.header_items())
            body_raw = req.data.decode("utf-8") if isinstance(req.data, (bytes, bytearray)) else ""
            calls.append({"method": method, "url": url, "headers": hdrs, "body": body_raw})
            if method == "GET":
                return _FakeResp(200, {"items": [{"id": "item-1"}], "auth_seen": hdrs.get("X-api-key", hdrs.get("X-API-Key", ""))})
            if method == "POST":
                return _FakeResp(201, {"created": True, "echo": json.loads(body_raw or "{}")})
            if method == "DELETE":
                return _FakeResp(200, {"deleted": True, "url": url})
            return _FakeResp(200, {"ok": True})

    monkeypatch.setattr(cns_llm_router, "_build_llm_opener", lambda is_loopback=False: _FakeOpener())
    return calls


# ---------------------------------------------------------------------------
# 1. CLI Tests (`cns ambient` & `cns openapi`)
# ---------------------------------------------------------------------------


def test_cli_ambient_full_lifecycle(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _init_repo(tmp_path, "cli_ambient_repo", with_epic=False)

    # 1. Solo status
    rc, out, _ = _run_cli(["ambient", "status", "--repo", str(repo), "--json"], capsys)
    assert rc == 0
    st0 = json.loads(out)
    assert st0["solo"] is True
    assert st0["radar"] == ""

    # 2. Heartbeats from two sessions + exclude_private filter
    rc, out, _ = _run_cli(
        [
            "ambient",
            "heartbeat",
            "--repo",
            str(repo),
            "--session-id",
            "sess-1",
            "--agent",
            "ag-chat",
            "--tool",
            "antigravity",
            "--intent",
            "wire cli",
            "--paths",
            "src/app.py",
            ".cns-local/secret.json",
            "--branch",
            "main",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert json.loads(out)["active_peer_count"] == 0

    rc, out, _ = _run_cli(
        [
            "ambient",
            "heartbeat",
            "--repo",
            str(repo),
            "--session-id",
            "sess-2",
            "--agent",
            "claude-chat",
            "--tool",
            "claude",
            "--paths",
            "README.md",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert json.loads(out)["active_peer_count"] == 1

    rc, out, _ = _run_cli(
        ["ambient", "status", "--repo", str(repo), "--session-id", "sess-2", "--exclude-private", "--json"],
        capsys,
    )
    assert rc == 0
    st1 = json.loads(out)
    assert st1["solo"] is False
    assert "[CNS AMBIENT]" in st1["radar"]
    s1_rec = next(s for s in st1["sessions"] if s["session_id"] == "sess-1")
    assert ".cns-local/secret.json" not in s1_rec["paths"]
    assert s1_rec["has_private_paths"] is True

    # 3. Clean lease for sess-1, overlapping lease for sess-2 -> exit 2 + CONFLICT-01
    rc, out, _ = _run_cli(
        [
            "ambient",
            "lease",
            "--repo",
            str(repo),
            "--session-id",
            "sess-1",
            "--agent",
            "ag-chat",
            "--paths",
            "src/app.py",
            "--intent",
            "edit app",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert json.loads(out)["action"] == "allow"

    rc, out, _ = _run_cli(
        [
            "ambient",
            "lease",
            "--repo",
            str(repo),
            "--session-id",
            "sess-2",
            "--agent",
            "claude-chat",
            "--paths",
            "src/*.py",
            "--intent",
            "refactor src",
            "--json",
        ],
        capsys,
    )
    assert rc == 2
    overlap_res = json.loads(out)
    assert overlap_res["ok"] is False
    assert overlap_res["action"] == "negotiate"
    cid = overlap_res["conflict_id"]
    assert cid == "CONFLICT-01"

    # 4. Incompatible negotiate -> escalate -> answer
    rc, out, _ = _run_cli(
        [
            "ambient",
            "negotiate",
            cid,
            "--repo",
            str(repo),
            "--session-id",
            "sess-2",
            "--agent",
            "claude-chat",
            "--proposal",
            "both need src/app.py",
            "--incompatible",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert json.loads(out)["resolved"] is False

    rc, out, _ = _run_cli(
        [
            "ambient",
            "escalate",
            cid,
            "--repo",
            str(repo),
            "--session-id",
            "sess-2",
            "--agent",
            "claude-chat",
            "--question",
            "Who edits src/app.py first?",
            "--options",
            "ag-chat first",
            "claude-chat first",
            "--reason",
            "direct file collision",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    esc = json.loads(out)
    assert esc["spokesperson_session_id"] == "sess-1"
    assert esc["action"] == "hold_wait_user"

    rc, out, _ = _run_cli(
        [
            "ambient",
            "answer",
            cid,
            "--repo",
            str(repo),
            "--answer",
            "ag-chat edits src/app.py first",
            "--answered-by",
            "owner",
            "--session-id",
            "sess-1",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    ans = json.loads(out)
    assert ans["status"] == "resolved"
    assert ans["answer"] == "ag-chat edits src/app.py first"


def test_cli_openapi_lifecycle_and_dry_run_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _init_repo(tmp_path, "cli_openapi_repo", with_epic=False)
    http_calls = _install_inprocess_loopback(monkeypatch)
    spec_path = _write_loopback_spec(repo, 18080)
    secret_token = "demo-api-key-val-987654"
    monkeypatch.setenv("DEMO_API_KEY", secret_token)

    # 1. Add with apiKey scheme (normalized to api_key)
    rc, out, _ = _run_cli(
        [
            "openapi",
            "add",
            "local_api",
            str(spec_path.name),
            "--repo",
            str(repo),
            "--allowed-hosts",
            "127.0.0.1",
            "--auth-scheme",
            "apiKey",
            "--auth-env",
            "DEMO_API_KEY",
            "--auth-header",
            "X-API-Key",
            "--allow-mutations",
            "--allow-loopback-http",
            "--description",
            "Loopback test spec",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    added = json.loads(out)
    assert added["auth_scheme"] == "api_key"
    assert added["auth_env"] == "DEMO_API_KEY"
    assert secret_token not in (repo / "cns_openapi.yaml").read_text(encoding="utf-8")

    # 2. List, inspect, operations
    rc, out, _ = _run_cli(["openapi", "list", "--repo", str(repo), "--json"], capsys)
    assert rc == 0 and json.loads(out)["count"] == 1

    rc, out, _ = _run_cli(["openapi", "inspect", "local_api", "--repo", str(repo), "--json"], capsys)
    assert rc == 0 and json.loads(out)["operation_count"] == 3

    rc, out, _ = _run_cli(
        ["openapi", "operations", "local_api", "--repo", str(repo), "--method", "DELETE", "--json"],
        capsys,
    )
    assert rc == 0
    ops = json.loads(out)["operations"]
    assert len(ops) == 1 and ops[0]["operation_id"] == "delete_item"

    # 3. Call defaults to dry-run (zero HTTP traffic)
    rc, out, _ = _run_cli(
        ["openapi", "call", "local_api", "list_items", "--repo", str(repo), "--json"],
        capsys,
    )
    assert rc == 0
    dry = json.loads(out)
    assert dry["mode"] == "dry_run"
    assert dry["executed"] is False
    assert dry["headers"]["X-API-Key"] == "<env:DEMO_API_KEY>"
    assert http_calls == []

    # 4. Call --execute on GET succeeds and sends env header
    rc, out, _ = _run_cli(
        ["openapi", "call", "local_api", "list_items", "--repo", str(repo), "--execute", "--json"],
        capsys,
    )
    assert rc == 0
    live_get = json.loads(out)
    assert live_get["executed"] is True
    assert live_get["status_code"] == 200
    assert live_get["response_json"]["items"][0]["id"] == "item-1"
    assert secret_token not in json.dumps(live_get)

    # 5. Call --execute on DELETE without --human-approved is DENIED (exit 1)
    rc, out, _ = _run_cli(
        [
            "openapi",
            "call",
            "local_api",
            "delete_item",
            "--repo",
            str(repo),
            "--params",
            '{"item_id":"item-1"}',
            "--execute",
            "--json",
        ],
        capsys,
    )
    assert rc == 1
    denied = json.loads(out)
    assert denied["allowed"] is False
    assert denied["reason_code"] == "irreversible_requires_human_approval"

    # 6. Call --execute --human-approved on DELETE succeeds
    rc, out, _ = _run_cli(
        [
            "openapi",
            "call",
            "local_api",
            "delete_item",
            "--repo",
            str(repo),
            "--params",
            '{"item_id":"item-1"}',
            "--execute",
            "--human-approved",
            "--json",
        ],
        capsys,
    )
    assert rc == 0
    assert json.loads(out)["response_json"]["deleted"] is True

    # 7. Remove leaves spec file intact
    rc, out, _ = _run_cli(["openapi", "remove", "local_api", "--repo", str(repo), "--json"], capsys)
    assert rc == 0 and json.loads(out)["removed"] is True
    assert spec_path.is_file()


def test_cli_subprocess_help_smoke() -> None:
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "ambient", "--help"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "heartbeat" in proc.stdout and "escalate" in proc.stdout

    proc2 = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "openapi", "--help"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc2.returncode == 0
    assert "operations" in proc2.stdout and "call" in proc2.stdout


# ---------------------------------------------------------------------------
# 2. MCP Tools & Profile Boundaries
# ---------------------------------------------------------------------------


def test_mcp_v223_tools_profiles_and_walls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_repo(tmp_path, "mcp_v223_repo", with_epic=True)
    http_calls = _install_inprocess_loopback(monkeypatch)
    spec_path = _write_loopback_spec(repo, 18081)
    monkeypatch.setenv("MCP_API_TOKEN", "mcp-secret-token-value-112233")
    cns_openapi.register_openapi_spec(
        repo,
        name="local_api",
        spec_source=spec_path,
        allowed_hosts=("127.0.0.1",),
        auth_scheme="bearer",
        auth_env="MCP_API_TOKEN",
        allow_mutations=True,
        allow_loopback_http=True,
    )

    # Profile counts & boundaries
    expected_counts = {
        "readonly": 42,
        "owner_readonly": 42,
        "inbox_only": 2,
        "core": 20,
        "cos": 83,
        "full": 85,
    }
    listed_names: dict[str, set[str]] = {}
    for prof, exp in expected_counts.items():
        mcp_srv = cns_mcp.EosMcpServer(repo, profile=prof, agent="tester")
        tools = mcp_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        assert len(tools) == exp, f"Profile {prof} expected {exp}, got {len(tools)}"
        listed_names[prof] = {t["name"] for t in tools}

    assert len(cns_mcp.CORE_PROFILE_TOOLS) == 20
    for new_tool in ("cns_ambient_status", "cns_ambient_conflict_resolve", "cns_openapi_list", "cns_openapi_call"):
        assert new_tool not in listed_names["core"]
        assert new_tool not in listed_names["inbox_only"]
        assert cns_mcp.TOOL_REGISTRY[new_tool].input_schema["additionalProperties"] is False

    for r_tool in ("cns_ambient_status", "cns_openapi_list"):
        assert r_tool in listed_names["readonly"]
        assert r_tool in listed_names["owner_readonly"]
        assert cns_mcp.TOOL_REGISTRY[r_tool].effect_class == "read"

    for w_tool in ("cns_ambient_conflict_resolve", "cns_openapi_call"):
        assert w_tool not in listed_names["readonly"]
        assert w_tool not in listed_names["owner_readonly"]
        assert w_tool in listed_names["cos"]
        assert w_tool in listed_names["full"]
        assert cns_mcp.TOOL_REGISTRY[w_tool].effect_class == "change"

    # Seed ambient conflict with private path using current time so TTL is active
    now = time.time()
    cns_ambient.acquire_ambient_lease(
        repo, session_id="s1", agent="ag-1", paths=[".cns-local/priv.json", "src/app.py"], now_ts=now + 1.0
    )
    ov = cns_ambient.acquire_ambient_lease(repo, session_id="s2", agent="ag-2", paths=["src/app.py"], now_ts=now + 2.0)
    cid = ov["conflict_id"]

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly", agent="ro-agent")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos-agent")

    # cns_ambient_status in readonly masks private paths & scrubs repo_root
    is_err, amb_st = _call_mcp(ro_srv, "cns_ambient_status", {})
    assert is_err is False
    assert amb_st["outcome_state"] == "done"
    assert "repo_root" not in amb_st
    s1_info = next(s for s in amb_st["sessions"] if s["session_id"] == "s1")
    assert ".cns-local/priv.json" not in s1_info["paths"]
    assert s1_info["has_private_paths"] is True

    # readonly blocks cns_ambient_conflict_resolve & cns_openapi_call
    is_err, denied_ro = _call_mcp(ro_srv, "cns_ambient_conflict_resolve", {"conflict_id": cid, "answer": "nope"})
    assert is_err is True and denied_ro["error_type"] == "ProfileDeniedError"

    # cos resolves conflict
    is_err, resolved = _call_mcp(
        cos_srv,
        "cns_ambient_conflict_resolve",
        {"conflict_id": cid, "answer": "ag-1 proceeds first", "create_decision": True},
    )
    assert is_err is False
    assert resolved["status"] == "resolved"
    assert resolved["outcome_state"] == "applied"
    assert resolved["decision_id"].startswith("DEC-AMB-")

    # cns_openapi_list lists & inspects without leaking secret or host path
    is_err, oa_list = _call_mcp(ro_srv, "cns_openapi_list", {})
    assert is_err is False and oa_list["count"] == 1 and oa_list["outcome_state"] == "done"
    is_err, oa_insp = _call_mcp(ro_srv, "cns_openapi_list", {"spec": "local_api", "method": "GET"})
    assert is_err is False and oa_insp["operation_count"] == 1
    assert "mcp-secret-token-value-112233" not in json.dumps(oa_insp)

    # cns_openapi_call defaults to dry_run
    is_err, oa_dry = _call_mcp(cos_srv, "cns_openapi_call", {"spec": "local_api", "operation_id": "list_items"})
    assert is_err is False
    assert oa_dry["mode"] == "dry_run"
    assert oa_dry["executed"] is False
    assert oa_dry["outcome_state"] == "done"
    assert http_calls == []

    # cns_openapi_call rejects extra human_approved arg via additionalProperties=false
    is_err, oa_extra = _call_mcp(
        cos_srv,
        "cns_openapi_call",
        {"spec": "local_api", "operation_id": "delete_item", "execute": True, "human_approved": True},
    )
    assert is_err is True and oa_extra["error_type"] == "InvalidArgumentsError"

    # cns_openapi_call refuses irreversible DELETE over MCP (human_approved=False wall)
    is_err, oa_del = _call_mcp(
        cos_srv,
        "cns_openapi_call",
        {"spec": "local_api", "operation_id": "delete_item", "path_params": {"item_id": "1"}, "execute": True},
    )
    assert is_err is True
    assert oa_del["error_type"] == "OpenAPIGateDeniedError"
    assert oa_del["outcome_state"] == "refused"

    # cns_openapi_call executes GET when execute=True
    is_err, oa_exec = _call_mcp(
        cos_srv,
        "cns_openapi_call",
        {"spec": "local_api", "operation_id": "list_items", "execute": True},
    )
    assert is_err is False
    assert oa_exec["executed"] is True
    assert oa_exec["outcome_state"] == "applied"
    assert "<untrusted_openapi_response" in oa_exec["fenced_response"]
    assert "mcp-secret-token-value-112233" not in json.dumps(oa_exec)


# ---------------------------------------------------------------------------
# 3. Dashboard HTTP API (`cns_site.py`)
# ---------------------------------------------------------------------------


def test_dashboard_http_ambient_and_openapi_endpoints(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "http_v223_repo", with_epic=True)
    spec_path = _write_loopback_spec(repo, 9999)
    cns_openapi.register_openapi_spec(
        repo,
        name="orders",
        spec_source=spec_path,
        allowed_hosts=("127.0.0.1",),
        auth_scheme="bearer",
        auth_env="ORDERS_TOKEN",
        allow_loopback_http=True,
    )

    now_http = time.time()
    cns_ambient.acquire_ambient_lease(repo, session_id="s1", agent="ag-1", paths=["src/app.py"], now_ts=now_http)
    ov = cns_ambient.acquire_ambient_lease(repo, session_id="s2", agent="ag-2", paths=["src/app.py"], now_ts=now_http + 1.0)
    cid = ov["conflict_id"]

    ro_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic_mod)
    wr_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": wr_srv.cns_csrf_token}

        # GET /api/ambient/status
        st, amb = _dispatch_site(wr_srv, "GET", "/api/ambient/status?exclude_private=1")
        assert st == 200
        assert amb["ok"] is True
        assert amb["exclude_private"] is True
        assert len(amb["open_conflicts"]) == 1

        # GET /api/openapi/specs (zero secrets)
        st, oa = _dispatch_site(wr_srv, "GET", "/api/openapi/specs")
        assert st == 200
        assert oa["ok"] is True
        assert oa["count"] == 1
        assert oa["specs"][0]["name"] == "orders"
        assert oa["specs"][0]["operation_count"] == 3

        # POST /api/ambient/resolve security walls: 405 read-only, 403 bad CSRF, 403 bad Host
        st_ro, _ = _dispatch_site(
            ro_srv,
            "POST",
            "/api/ambient/resolve",
            body_json={"conflict_id": cid, "answer": "x"},
            headers={"X-SwarmCNS-CSRF": ro_srv.cns_csrf_token},
        )
        assert st_ro == 405

        st_csrf, _ = _dispatch_site(
            wr_srv,
            "POST",
            "/api/ambient/resolve",
            body_json={"conflict_id": cid, "answer": "x"},
            headers={"X-SwarmCNS-CSRF": "bad-token"},
        )
        assert st_csrf == 403

        st_host, _ = _dispatch_site(
            wr_srv,
            "POST",
            "/api/ambient/resolve",
            body_json={"conflict_id": cid, "answer": "x"},
            headers=hdrs,
            host_header="evil.example:8765",
        )
        assert st_host == 403

        # Valid POST /api/ambient/resolve unblocks conflict & creates decision
        st_ok, res = _dispatch_site(
            wr_srv,
            "POST",
            "/api/ambient/resolve",
            body_json={"conflict_id": cid, "answer": "s1 goes first", "answered_by": "owner", "create_decision": True},
            headers=hdrs,
        )
        assert st_ok == 200
        assert res["ok"] is True
        assert res["status"] == "resolved"
        assert res["decision_id"].startswith("DEC-AMB-")
    finally:
        ro_srv.server_close()
        wr_srv.server_close()


# ---------------------------------------------------------------------------
# 4. Trust/Packaging/Extensions Sync & cns_factory Bearer Regex Polish
# ---------------------------------------------------------------------------


def test_trust_packaging_extensions_and_factory_bearer_polish() -> None:
    assert "cns_ambient.py" in cns_trust.CORE_REQUIRED_EOS_FILES
    assert "cns_openapi.py" in cns_trust.CORE_REQUIRED_EOS_FILES
    assert "cns_ambient.py" in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS
    assert "cns_openapi.py" in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS
    assert "ambient" in cns_extensions.RESERVED_CLI_COMMANDS
    assert "openapi" in cns_extensions.RESERVED_CLI_COMMANDS

    # Lowercase prose phrases after "Bearer" are NOT flagged as embedded secret literals
    prose_yaml = "description: Uses Bearer auth.header.note and bearer token-format.spec for docs\n"
    assert cns_factory._check_no_embedded_secrets(prose_yaml, {"description": prose_yaml}) == []

    # Real Bearer token literals ARE still rejected
    real_bearer_yaml = "note: Bearer AbCdEfGhIjKlMnOpQrSt1234\n"
    violations = cns_factory._check_no_embedded_secrets(real_bearer_yaml, {"note": "ok"})
    assert any("Bearer token literal" in v for v in violations)
