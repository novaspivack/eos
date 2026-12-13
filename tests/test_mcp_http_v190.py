"""Tests for EOS v1.9.0 Hardened Loopback Streamable-HTTP MCP Transport (S3-02e)."""

from __future__ import annotations

import itertools
import json
import os
import stat
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
for _p in (ROOT, FRAMEWORK):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_mcp  # noqa: E402
import cns_mcp_http  # noqa: E402


def _init_minimal_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(".eos-local/\n", encoding="utf-8")
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        "streams:\n"
        "  - id: inbox\n"
        "    title: Inbox\n"
        "    kind: triage_inbox\n"
        "  - id: private_notes\n"
        "    title: Private Notes\n"
        "    kind: custom\n"
        "    private: true\n",
        encoding="utf-8",
    )
    return repo


def test_evaluate_mcp_http_auth_gate_exhaustive_64_states() -> None:
    states = list(itertools.product([False, True], repeat=6))
    assert len(states) == 64

    seen_decisions: set[str] = set()
    allow_count = 0
    for is_lb, store_ok, bearer_ok, rate_ok, prof_ok, meth_ok in states:
        dec = cns_mcp_http.evaluate_mcp_http_auth_gate(
            is_lb, store_ok, bearer_ok, rate_ok, prof_ok, meth_ok
        )
        assert dec in cns_mcp_http.VALID_MCP_HTTP_AUTH_DECISIONS
        seen_decisions.add(dec)
        if is_lb and store_ok and bearer_ok and rate_ok and prof_ok and meth_ok:
            assert dec == "allow_mcp_http"
            allow_count += 1
        else:
            assert dec != "allow_mcp_http"

    assert allow_count == 1
    assert seen_decisions == set(cns_mcp_http.VALID_MCP_HTTP_AUTH_DECISIONS)


def test_loopback_bind_host_and_http_host_header_validation() -> None:
    assert cns_mcp_http.is_loopback_bind_host("127.0.0.1") is True
    assert cns_mcp_http.is_loopback_bind_host("::1") is True
    assert cns_mcp_http.is_loopback_bind_host("localhost") is True
    assert cns_mcp_http.is_loopback_bind_host("LOCALHOST") is True

    for bad in (
        "0.0.0.0",
        "::",
        "127.0.0.2",
        "192.168.1.10",
        "10.0.0.1",
        "mcp.swarmcns.ai",
        "127.0.0.1:8766",
        " localhost",
        "localhost\n",
        "",
    ):
        assert cns_mcp_http.is_loopback_bind_host(bad) is False, f"Expected refusal for {bad!r}"

    assert cns_mcp_http.is_allowed_http_host_header("127.0.0.1:8766") is True
    assert cns_mcp_http.is_allowed_http_host_header("localhost:8766") is True
    assert cns_mcp_http.is_allowed_http_host_header("[::1]:8766") is True
    assert cns_mcp_http.is_allowed_http_host_header("evil.example") is False
    assert (
        cns_mcp_http.is_allowed_http_host_header(
            "mcp.swarmcns.ai", allowed_hosts=("mcp.swarmcns.ai",)
        )
        is True
    )


def test_token_store_0600_hashing_rotation_and_symlink_safety(tmp_path: Path) -> None:
    repo = _init_minimal_repo(tmp_path)
    created = cns_mcp_http.ensure_mcp_http_token(repo, label="primary", profile="owner_readonly")
    assert created["ok"] is True
    assert created["created"] is True
    assert created["rotated"] is False
    raw_token = created["token"]
    assert isinstance(raw_token, str) and raw_token.startswith("cns_mcp_")

    tok_path = Path(created["token_path"])
    assert tok_path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(tok_path.stat().st_mode) == 0o600

    # Raw bearer token must NEVER be stored on disk in plaintext.
    disk_text = tok_path.read_text(encoding="utf-8")
    assert raw_token not in disk_text
    assert created["fingerprint"] in disk_text

    # Non-rotating follow-up call does not re-emit plaintext token.
    second = cns_mcp_http.ensure_mcp_http_token(repo, label="primary", profile="owner_readonly")
    assert second["created"] is False
    assert second["rotated"] is False
    assert second["token"] is None
    assert second["fingerprint"] == created["fingerprint"]

    # Valid verification passes; wrong token or mismatched profile fails.
    ok_ver = cns_mcp_http.verify_mcp_http_bearer(repo, raw_token, expected_profile="owner_readonly")
    assert ok_ver["valid"] is True
    assert ok_ver["matched"] is True
    assert ok_ver["token_store_valid_0600"] is True

    wrong_ver = cns_mcp_http.verify_mcp_http_bearer(repo, "cns_mcp_wrong_token_value", expected_profile="owner_readonly")
    assert wrong_ver["valid"] is False
    assert wrong_ver["matched"] is False
    assert wrong_ver["token_store_valid_0600"] is True

    mismatch_ver = cns_mcp_http.verify_mcp_http_bearer(repo, raw_token, expected_profile="full")
    assert mismatch_ver["matched"] is True
    assert mismatch_ver["profile_valid"] is False
    assert mismatch_ver["valid"] is False

    # Rotation invalidates the previous token.
    rotated = cns_mcp_http.ensure_mcp_http_token(
        repo, label="primary", profile="owner_readonly", rotate=True
    )
    assert rotated["rotated"] is True
    new_token = rotated["token"]
    assert isinstance(new_token, str) and new_token != raw_token
    assert cns_mcp_http.verify_mcp_http_bearer(repo, raw_token, expected_profile="owner_readonly")["matched"] is False
    assert cns_mcp_http.verify_mcp_http_bearer(repo, new_token, expected_profile="owner_readonly")["valid"] is True

    # Relaxing permissions to 0o644 fails closed on POSIX.
    if os.name != "nt":
        os.chmod(tok_path, 0o644)
        bad_mode_ver = cns_mcp_http.verify_mcp_http_bearer(repo, new_token, expected_profile="owner_readonly")
        assert bad_mode_ver["token_store_valid_0600"] is False
        assert bad_mode_ver["valid"] is False
        os.chmod(tok_path, 0o600)

    # Corrupt JSON fails closed.
    tok_path.write_text("{corrupt", encoding="utf-8")
    corrupt_ver = cns_mcp_http.verify_mcp_http_bearer(repo, new_token, expected_profile="owner_readonly")
    assert corrupt_ver["token_store_valid_0600"] is False


def test_token_store_rejects_symlink(tmp_path: Path) -> None:
    if not hasattr(os, "symlink"):
        pytest.skip("symlinks unavailable on platform")
    repo = _init_minimal_repo(tmp_path)
    real_target = tmp_path / "external_tokens.json"
    real_target.write_text('{"schema_version": 1, "tokens": {}}', encoding="utf-8")
    if os.name != "nt":
        os.chmod(real_target, 0o600)
    link_path = repo / ".eos-local" / "mcp_http_tokens.json"
    try:
        os.symlink(real_target, link_path)
    except OSError:
        pytest.skip("symlink creation not permitted")

    ver = cns_mcp_http.verify_mcp_http_bearer(repo, "cns_mcp_anything", expected_profile="readonly")
    assert ver["token_store_valid_0600"] is False
    assert ver["valid"] is False


def test_rate_limiter_rolling_window_and_per_token_isolation() -> None:
    now = [1000.0]
    limiter = cns_mcp_http.McpHttpRateLimiter(max_requests=3, window_seconds=60.0, clock=lambda: now[0])

    for idx in range(3):
        allowed, rem, retry_after = limiter.consume("tok_a")
        assert allowed is True
        assert rem == 2 - idx
        assert retry_after == 0

    blocked, rem, retry_after = limiter.consume("tok_a")
    assert blocked is False
    assert rem == 0
    assert retry_after == 60

    # Token B has an independent bucket.
    allowed_b, rem_b, _ = limiter.consume("tok_b")
    assert allowed_b is True
    assert rem_b == 2

    # Advancing past window frees slots for token A.
    now[0] += 60.1
    allowed_after, rem_after, _ = limiter.consume("tok_a")
    assert allowed_after is True
    assert rem_after == 2


def test_process_mcp_http_request_auth_rate_limit_and_audit_redaction(tmp_path: Path) -> None:
    repo = _init_minimal_repo(tmp_path)
    tok_info = cns_mcp_http.ensure_mcp_http_token(repo, label="ro", profile="readonly")
    raw_token = str(tok_info["token"])
    fp = str(tok_info["fingerprint"])

    ping_body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode("utf-8")

    # 1. Non-loopback host refusal -> 403
    non_lb = cns_mcp_http.process_mcp_http_request(
        repo,
        host="0.0.0.0",
        auth_header=f"Bearer {raw_token}",
        body_bytes=ping_body,
        profile="readonly",
    )
    assert non_lb["status_code"] == 403
    assert non_lb["decision"] == "deny_non_loopback_bind"

    # 2. Missing / wrong bearer token -> 401
    missing_auth = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header="",
        body_bytes=ping_body,
        profile="readonly",
    )
    assert missing_auth["status_code"] == 401
    assert missing_auth["decision"] == "deny_unauthorized_bearer"
    assert "WWW-Authenticate" in missing_auth["headers"]

    wrong_auth = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header="Bearer cns_mcp_not_a_real_token",
        body_bytes=ping_body,
        profile="readonly",
    )
    assert wrong_auth["status_code"] == 401
    assert wrong_auth["decision"] == "deny_unauthorized_bearer"

    # 3. Profile mismatch -> 403
    wrong_prof = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_token}",
        body_bytes=ping_body,
        profile="owner_readonly",
    )
    assert wrong_prof["status_code"] == 403
    assert wrong_prof["decision"] == "deny_invalid_profile"

    # 4. Disallowed JSON-RPC method -> 405
    bad_method = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_token}",
        body_bytes=json.dumps({"jsonrpc": "2.0", "id": 2, "method": "admin/exec"}).encode("utf-8"),
        profile="readonly",
    )
    assert bad_method["status_code"] == 405
    assert bad_method["decision"] == "deny_method_not_allowed"

    # 5. Valid dispatch + rate-limit overflow -> 200 then 429
    limiter = cns_mcp_http.McpHttpRateLimiter(max_requests=2, window_seconds=60.0)
    calls: list[dict[str, Any]] = []

    def _mock_handler(payload: dict[str, Any], profile: str = "readonly") -> dict[str, Any]:
        calls.append({"payload": payload, "profile": profile})
        return {"jsonrpc": "2.0", "id": payload.get("id"), "result": {"pong": True}}

    for _ in range(2):
        ok_res = cns_mcp_http.process_mcp_http_request(
            repo,
            host="127.0.0.1",
            auth_header=f"Bearer {raw_token}",
            body_bytes=ping_body,
            profile="readonly",
            rate_limiter=limiter,
            handler_fn=_mock_handler,
        )
        assert ok_res["status_code"] == 200
        assert ok_res["decision"] == "allow_mcp_http"
        assert ok_res["body"]["result"] == {"pong": True}

    assert len(calls) == 2

    rate_limited = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_token}",
        body_bytes=ping_body,
        profile="readonly",
        rate_limiter=limiter,
        handler_fn=_mock_handler,
    )
    assert rate_limited["status_code"] == 429
    assert rate_limited["decision"] == "deny_rate_limited_429"
    assert int(rate_limited["headers"]["Retry-After"]) >= 1

    # 6. Notification returns 202 with empty body
    notif_res = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {raw_token}",
        body_bytes=json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}).encode("utf-8"),
        profile="readonly",
        handler_fn=lambda _p: None,
    )
    assert notif_res["status_code"] == 202
    assert notif_res["body_bytes"] == b""

    # 7. Audit log must be 0o600 and NEVER contain raw bearer token.
    audit_path = repo / cns_mcp_http.MCP_HTTP_AUDIT_REL_PATH
    assert audit_path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(audit_path.stat().st_mode) == 0o600
    audit_raw = audit_path.read_text(encoding="utf-8")
    assert raw_token not in audit_raw
    assert fp in audit_raw
    entries = [json.loads(line) for line in audit_raw.splitlines() if line.strip()]
    assert any(e["status_code"] == 429 for e in entries)
    assert any(e["status_code"] == 401 for e in entries)
    assert any(e["status_code"] == 200 and e["token_fingerprint"] == fp for e in entries)


def test_real_eos_mcp_dispatch_readonly_vs_owner_readonly(tmp_path: Path) -> None:
    repo = _init_minimal_repo(tmp_path)
    ro_tok = str(cns_mcp_http.ensure_mcp_http_token(repo, label="ro", profile="readonly")["token"])
    owner_tok = str(
        cns_mcp_http.ensure_mcp_http_token(repo, label="owner", profile="owner_readonly")["token"]
    )

    list_body = json.dumps({"jsonrpc": "2.0", "id": 10, "method": "tools/list", "params": {}}).encode("utf-8")
    ro_list = cns_mcp_http.process_mcp_http_request(
        repo, host="127.0.0.1", auth_header=f"Bearer {ro_tok}", body_bytes=list_body, profile="readonly"
    )
    assert ro_list["status_code"] == 200
    ro_tools = {t["name"] for t in ro_list["body"]["result"]["tools"]}
    assert "cns_overview" in ro_tools
    assert "cns_claim" not in ro_tools

    owner_list = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {owner_tok}",
        body_bytes=list_body,
        profile="owner_readonly",
    )
    assert owner_list["status_code"] == 200
    owner_tools = {t["name"] for t in owner_list["body"]["result"]["tools"]}
    assert "cns_overview" in owner_tools
    assert "cns_claim" not in owner_tools
    assert "cns_inbox_add" not in owner_tools
    for tname in owner_tools:
        assert cns_mcp.TOOL_REGISTRY[tname].tier == "read"

    # Calling write or human-only escape tools under owner_readonly must be denied.
    for blocked_tool in ("cns_claim", "cns_policy_activate"):
        call_body = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": blocked_tool, "arguments": {}},
            }
        ).encode("utf-8")
        res = cns_mcp_http.process_mcp_http_request(
            repo,
            host="127.0.0.1",
            auth_header=f"Bearer {owner_tok}",
            body_bytes=call_body,
            profile="owner_readonly",
        )
        assert res["status_code"] == 200
        assert res["body"]["result"]["isError"] is True
        err_payload = json.loads(res["body"]["result"]["content"][0]["text"])
        assert err_payload["error_type"] in ("ProfileDeniedError", "HumanOnlyEscapeDenied")

    # Overview under readonly enforces exclude_private=True; owner_readonly permits exclude_private=False.
    ov_body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 12,
            "method": "tools/call",
            "params": {"name": "cns_overview", "arguments": {"exclude_private": False}},
        }
    ).encode("utf-8")
    ro_ov = cns_mcp_http.process_mcp_http_request(
        repo, host="127.0.0.1", auth_header=f"Bearer {ro_tok}", body_bytes=ov_body, profile="readonly"
    )
    ro_ov_data = json.loads(ro_ov["body"]["result"]["content"][0]["text"])
    assert ro_ov_data["exclude_private"] is True

    owner_ov = cns_mcp_http.process_mcp_http_request(
        repo,
        host="127.0.0.1",
        auth_header=f"Bearer {owner_tok}",
        body_bytes=ov_body,
        profile="owner_readonly",
    )
    owner_ov_data = json.loads(owner_ov["body"]["result"]["content"][0]["text"])
    assert owner_ov_data["exclude_private"] is False


def test_create_mcp_http_server_refuses_non_loopback_bind(tmp_path: Path) -> None:
    repo = _init_minimal_repo(tmp_path)
    with pytest.raises(ValueError, match="non-loopback"):
        cns_mcp_http.create_mcp_http_server(repo, host="0.0.0.0", port=0)
    with pytest.raises(ValueError, match="non-loopback"):
        cns_mcp_http.create_mcp_http_server(repo, host="::", port=0)


def test_live_loopback_mcp_http_server_e2e(tmp_path: Path) -> None:
    repo = _init_minimal_repo(tmp_path)
    tok_info = cns_mcp_http.ensure_mcp_http_token(repo, label="live", profile="owner_readonly")
    raw_token = str(tok_info["token"])

    try:
        server = cns_mcp_http.create_mcp_http_server(
            repo,
            host="127.0.0.1",
            port=0,
            profile="owner_readonly",
            rate_limit_per_min=3,
        )
    except OSError as exc:
        pytest.skip(f"Loopback TCP socket bind blocked by sandbox: {exc}")

    port = int(server.server_address[1])
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base_url = f"http://127.0.0.1:{port}"
        try:
            with opener.open(f"{base_url}/health", timeout=5.0) as resp:
                assert resp.status == 200
                health = json.loads(resp.read().decode("utf-8"))
                assert health["ok"] is True
                assert health["profile"] == "owner_readonly"
                assert raw_token not in json.dumps(health)
        except urllib.error.URLError as exc:
            reason = getattr(exc, "reason", None)
            if isinstance(reason, (PermissionError, OSError)) and getattr(reason, "errno", None) in (1, 13):
                pytest.skip(f"Loopback TCP connect blocked by sandbox: {reason}")
            raise

        # GET /mcp -> 405 Method Not Allowed
        with pytest.raises(urllib.error.HTTPError) as exc_get_mcp:
            opener.open(f"{base_url}/mcp", timeout=5.0)
        assert exc_get_mcp.value.code == 405

        # Unauthenticated POST /mcp -> 401
        unauth_req = urllib.request.Request(
            f"{base_url}/mcp",
            data=b'{"jsonrpc":"2.0","id":1,"method":"ping"}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            opener.open(unauth_req, timeout=5.0)
        assert exc_info.value.code == 401

        # 3 authenticated calls succeed; 4th hits 429 with Retry-After
        for req_id in range(1, 4):
            auth_req = urllib.request.Request(
                f"{base_url}/mcp",
                data=json.dumps({"jsonrpc": "2.0", "id": req_id, "method": "ping"}).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {raw_token}",
                },
                method="POST",
            )
            with opener.open(auth_req, timeout=5.0) as resp:
                assert resp.status == 200
                payload = json.loads(resp.read().decode("utf-8"))
                assert payload["id"] == req_id
                assert payload["result"] == {}

        over_req = urllib.request.Request(
            f"{base_url}/mcp",
            data=b'{"jsonrpc":"2.0","id":4,"method":"ping"}',
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {raw_token}",
            },
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_429:
            opener.open(over_req, timeout=5.0)
        assert exc_429.value.code == 429
        assert int(exc_429.value.headers.get("Retry-After", "0")) >= 1

        audit_text = (repo / cns_mcp_http.MCP_HTTP_AUDIT_REL_PATH).read_text(encoding="utf-8")
        assert raw_token not in audit_text
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


def test_cloudflare_tunnel_recipe_doc_complete() -> None:
    doc_path = ROOT / "examples" / "integrations" / "cloudflare-tunnel-remote-mcp.md"
    assert doc_path.is_file()
    text = doc_path.read_text(encoding="utf-8")
    for required in (
        "mcp.swarmcns.ai",
        "cloudflared",
        "CF-Access-Client-Id",
        "CF-Access-Client-Secret",
        "owner_readonly",
        "0o600",
        "127.0.0.1",
    ):
        assert required in text
