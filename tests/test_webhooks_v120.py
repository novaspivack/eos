"""Tests for EOS v1.2.0 Universal Outbound Signed Webhooks Engine (framework/cns_webhooks.py)."""

from __future__ import annotations

import hashlib
import hmac
import http.server
import io
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_webhooks


def _init_git_repo(repo_root: Path) -> None:
    subprocess.run(["git", "-C", str(repo_root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo_root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo_root), "config", "user.name", "Test User"], check=True)


def _mock_public_dns(monkeypatch: pytest.MonkeyPatch, ip: str = "93.184.216.34") -> None:
    real_getaddrinfo = socket.getaddrinfo
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET

    def _fake_getaddrinfo(host, port, *args, **kwargs):
        if host in ("127.0.0.1", "::1"):
            return real_getaddrinfo(host, port, *args, **kwargs)
        return [(family, socket.SOCK_STREAM, 6, "", (ip, int(port or 443)))]

    monkeypatch.setattr(cns_webhooks.socket, "getaddrinfo", _fake_getaddrinfo)


class _DummyResponse:
    def __init__(self, status: int = 200, body: bytes = b"ok") -> None:
        self.status = status
        self._body = body

    def getcode(self) -> int:
        return self.status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_DummyResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


def test_supported_events_exact() -> None:
    assert cns_webhooks.SUPPORTED_EVENTS == (
        "needs_human_decision",
        "human_permission_required",
        "budget_exceeded",
        "circuit_breaker_tripped",
        "paused",
        "resumed",
        "card_done",
        "gate_closed",
        "sentinel_ready",
        "stale_evidence_detected",
        "autopilot_status_digest",
        "custom",
    )


def test_load_webhooks_config_defaults_and_precedence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)

    repo = tmp_path / "repo"
    repo.mkdir()

    # Absent everywhere -> clean disabled defaults
    cfg = cns_webhooks.load_webhooks_config(repo)
    assert cfg["enabled"] is False
    assert cfg["targets"] == []
    assert cfg["source"] == "none"
    assert cfg["config_path"] is None

    # User-global fallback
    global_cfg = fake_home / ".cns" / "webhooks.yaml"
    global_cfg.parent.mkdir(parents=True)
    global_cfg.write_text(
        """
schema_version: 1
enabled: true
timeout_seconds: 999
targets:
  - id: global-slack
    url: https://hooks.slack.com/services/T000/B000/GLOBALTOKEN
    format: slack
    events: [paused, resumed]
""".lstrip(),
        encoding="utf-8",
    )
    cfg_global = cns_webhooks.load_webhooks_config(repo)
    assert cfg_global["source"] == "user_global"
    assert cfg_global["enabled"] is True
    assert cfg_global["timeout_seconds"] == cns_webhooks.MAX_TIMEOUT_SECONDS
    assert len(cfg_global["targets"]) == 1
    assert cfg_global["targets"][0]["id"] == "global-slack"

    # Repo-local (.cns-local/webhooks.yaml) takes precedence over user-global
    local_cfg = repo / ".cns-local" / "webhooks.yaml"
    local_cfg.parent.mkdir(parents=True)
    local_cfg.write_text(
        """
schema_version: 1
enabled: true
timeout_seconds: 0.01
targets:
  - id: local-zapier
    url: https://hooks.zapier.com/hooks/catch/123456/abcdef/
    format: zapier
    events: [needs_human_decision]
    secret_env: CNS_TEST_WEBHOOK_SECRET
""".lstrip(),
        encoding="utf-8",
    )
    cfg_local = cns_webhooks.load_webhooks_config(repo)
    assert cfg_local["source"] == "repo_local"
    assert cfg_local["timeout_seconds"] == cns_webhooks.MIN_TIMEOUT_SECONDS
    assert cfg_local["targets"][0]["id"] == "local-zapier"
    assert cfg_local["targets"][0]["secret_env"] == "CNS_TEST_WEBHOOK_SECRET"


def test_load_webhooks_config_refuses_tracked_or_nonlocal_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)

    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    # Tracked file outside .eos-local
    tracked = repo / "webhooks.yaml"
    tracked.write_text("enabled: true\ntargets: []\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "webhooks.yaml"], check=True)

    with pytest.raises(cns_webhooks.WebhookConfigError):
        cns_webhooks.load_webhooks_config(repo, config_path=tracked)

    # Even untracked repo file outside .eos-local is refused
    untracked_nonlocal = repo / "eos" / "webhooks.yaml"
    untracked_nonlocal.parent.mkdir()
    untracked_nonlocal.write_text("enabled: true\ntargets: []\n", encoding="utf-8")
    with pytest.raises(cns_webhooks.WebhookConfigError):
        cns_webhooks.load_webhooks_config(repo, config_path=untracked_nonlocal)

    # Force-tracked file inside .eos-local is ALSO refused
    local_cfg = repo / ".eos-local" / "webhooks.yaml"
    local_cfg.parent.mkdir()
    local_cfg.write_text("enabled: true\ntargets: []\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "-f", ".eos-local/webhooks.yaml"], check=True)

    with pytest.raises(cns_webhooks.WebhookConfigError):
        cns_webhooks.load_webhooks_config(repo)


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "http://hooks.example.com/catch/123",
        "http://127.0.0.1:8080/hook",
        "file:///etc/passwd",
        "ftp://example.com/hook",
        "gopher://example.com/1",
        "https://",
        "https:///missing-host",
        "https://user:secret@hooks.example.com/catch",
        "https://127.0.0.1/hook",
        "https://127.0.1.1:8443/hook",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.1/hook",
        "https://172.16.0.1/hook",
        "https://172.31.255.254/hook",
        "https://192.168.1.1/hook",
        "https://0.0.0.0/hook",
        "https://224.0.0.1/hook",
        "https://240.0.0.1/hook",
        "https://100.64.0.1/hook",
        "https://[::1]/hook",
        "https://[::]/hook",
        "https://[::ffff:127.0.0.1]/hook",
        "https://[::ffff:169.254.169.254]/latest/meta-data/",
        "https://[::ffff:10.0.0.1]/hook",
        "https://[fe80::1]/hook",
        "https://[fe80::1%25eth0]/hook",
        "https://[fc00::1]/hook",
        "https://[ff02::1]/hook",
        "https://2130706433/hook",
        "https://0x7f000001/hook",
        "https://localhost/hook",
        "https://sub.localhost/hook",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://hooks.example.com/bad\nline",
    ],
)
def test_validate_webhook_url_blocks_ssrf_and_invalid_schemes(bad_url: str) -> None:
    with pytest.raises(cns_webhooks.WebhookValidationError):
        cns_webhooks.validate_webhook_url(bad_url)


@pytest.mark.parametrize(
    "resolved_ip",
    [
        "127.0.0.1",
        "169.254.169.254",
        "10.20.30.40",
        "172.16.5.4",
        "192.168.0.10",
        "::1",
        "::ffff:127.0.0.1",
        "fe80::1",
    ],
)
def test_validate_webhook_url_blocks_dns_rebinding_to_private_ips(
    monkeypatch: pytest.MonkeyPatch, resolved_ip: str
) -> None:
    _mock_public_dns(monkeypatch, resolved_ip)
    with pytest.raises(cns_webhooks.WebhookSSRFError):
        cns_webhooks.validate_webhook_url("https://rebind.example.com/hook")


def test_validate_webhook_url_allows_public_and_opt_in_private(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_public_dns(monkeypatch, "93.184.216.34")
    assert (
        cns_webhooks.validate_webhook_url("https://hooks.zapier.com/hooks/catch/123456/abcdef/")
        == "https://hooks.zapier.com/hooks/catch/123456/abcdef/"
    )

    _mock_public_dns(monkeypatch, "2606:2800:220:1:248:1893:25c8:1946")
    assert (
        cns_webhooks.validate_webhook_url("https://hooks.example.org/v1/eos")
        == "https://hooks.example.org/v1/eos"
    )

    # allow_private=True allows private/loopback HTTPS URLs, but NEVER plaintext http:// or file://
    assert (
        cns_webhooks.validate_webhook_url("https://127.0.0.1:8443/hook", allow_private=True)
        == "https://127.0.0.1:8443/hook"
    )
    assert (
        cns_webhooks.validate_webhook_url("https://10.0.0.5/hook", allow_private=True)
        == "https://10.0.0.5/hook"
    )
    assert (
        cns_webhooks.validate_webhook_url("https://[::ffff:127.0.0.1]:8443/hook", allow_private=True)
        == "https://[::ffff:127.0.0.1]:8443/hook"
    )
    with pytest.raises(cns_webhooks.WebhookSSRFError):
        cns_webhooks.validate_webhook_url("http://127.0.0.1:8443/hook", allow_private=True)
    with pytest.raises(cns_webhooks.WebhookSSRFError):
        cns_webhooks.validate_webhook_url("file:///etc/passwd", allow_private=True)


@pytest.mark.parametrize(
    "redirect_target,dns_ip",
    [
        ("http://169.254.169.254/latest/meta-data/", "93.184.216.34"),
        ("https://127.0.0.1/admin", "93.184.216.34"),
        ("https://[::ffff:127.0.0.1]/admin", "93.184.216.34"),
        ("file:///etc/passwd", "93.184.216.34"),
        ("https://internal.example.com/hook", "10.0.0.1"),
    ],
)
def test_redirect_handler_blocks_ssrf_redirects(
    monkeypatch: pytest.MonkeyPatch, redirect_target: str, dns_ip: str
) -> None:
    _mock_public_dns(monkeypatch, dns_ip)
    handler = cns_webhooks._SSRFGuardedRedirectHandler(allow_private=False)
    req = urllib.request.Request("https://hooks.example.com/start", data=b"{}", method="POST")
    fp = io.BytesIO(b"redirect")

    with pytest.raises(cns_webhooks.WebhookSSRFError):
        handler.redirect_request(req, fp, 302, "Found", {"Location": redirect_target}, redirect_target)
    assert fp.closed

    # Also verify _build_ssrf_safe_opener lacks FileHandler, FTPHandler, and HTTPHandler
    opener = cns_webhooks._build_ssrf_safe_opener(allow_private=False)
    handler_types = {type(h).__name__ for h in opener.handlers}
    assert "FileHandler" not in handler_types
    assert "FTPHandler" not in handler_types
    assert "HTTPHandler" not in handler_types
    assert "_SSRFGuardedRedirectHandler" in handler_types


def test_dispatch_event_blocks_302_redirect_from_live_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)

    metadata_hit = {"called": False}

    class _RedirectHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
            self.end_headers()

        def log_message(self, format: str, *args) -> None:
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RedirectHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        repo = tmp_path / "repo"
        repo.mkdir()
        cfg_path = repo / ".eos-local" / "webhooks.yaml"
        cfg_path.parent.mkdir(parents=True)
        cfg_path.write_text(
            """
schema_version: 1
enabled: true
targets:
  - id: redirector
    url: https://hooks.example.test/catch/abc
    format: generic
    events: [custom]
""".lstrip(),
            encoding="utf-8",
        )
        _mock_public_dns(monkeypatch, "93.184.216.34")

        # Build a real OpenerDirector using _SSRFGuardedRedirectHandler + HTTP handler
        # routed to the local 302 server, verifying 302 -> metadata IP is blocked.
        class _LocalRedirectTestHTTPHandler(urllib.request.HTTPSHandler):
            def https_open(self, req: urllib.request.Request):
                if req.host == "169.254.169.254":
                    metadata_hit["called"] = True
                    raise AssertionError("SSRF redirect target must never be contacted")
                parsed = urllib.parse.urlsplit(req.full_url)
                local_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}{parsed.path}",
                    data=req.data,
                    headers=dict(req.header_items()),
                    method=req.get_method(),
                )
                local_req.timeout = getattr(req, "timeout", 5.0)
                return urllib.request.HTTPHandler().http_open(local_req)

        opener = urllib.request.OpenerDirector()
        opener.add_handler(_LocalRedirectTestHTTPHandler())
        opener.add_handler(urllib.request.HTTPDefaultErrorHandler())
        opener.add_handler(cns_webhooks._SSRFGuardedRedirectHandler(allow_private=False))
        opener.add_handler(urllib.request.HTTPErrorProcessor())

        with pytest.raises(cns_webhooks.WebhookSSRFError):
            cns_webhooks.dispatch_event(
                repo,
                "custom",
                summary="Test redirect block",
                raise_on_error=True,
                opener=opener,
            )
        assert metadata_hit["called"] is False
    finally:
        server.shutdown()
        server.server_close()


def test_redact_webhook_url() -> None:
    assert (
        cns_webhooks.redact_webhook_url("https://hooks.zapier.com/hooks/catch/123456/secret-token/")
        == "https://hooks.zapier.com/<redacted>"
    )
    assert (
        cns_webhooks.redact_webhook_url("https://maker.ifttt.com/trigger/eos/with/key/MY_SECRET_KEY?val=42")
        == "https://maker.ifttt.com/<redacted>?<redacted>"
    )
    assert (
        cns_webhooks.redact_webhook_url("https://user:pass@hooks.example.com:8443/api/webhooks/1/tok?a=b#frag")
        == "https://hooks.example.com:8443/<redacted>?<redacted>"
    )
    assert cns_webhooks.redact_webhook_url("https://hooks.example.com/") == "https://hooks.example.com/"
    assert cns_webhooks.redact_webhook_url("") == "<redacted>"
    assert cns_webhooks.redact_webhook_url("not-a-url") == "<redacted>"


def test_format_payload_all_five_formats() -> None:
    base = {
        "schema_version": 1,
        "event": "needs_human_decision",
        "repo_id": "demo-repo",
        "epic": "EPIC_017_ECO",
        "card": "S1-01",
        "actor": "owner",
        "summary": "Review Gate G1",
        "timestamp": "2026-12-08T05:56:00Z",
        "metadata": {"priority": "high", "count": 2},
    }

    generic = cns_webhooks.format_payload("generic", base)
    assert generic == base

    zapier = cns_webhooks.format_payload("zapier", base)
    assert zapier["event"] == "needs_human_decision"
    assert zapier["repo_id"] == "demo-repo"
    assert zapier["epic"] == "EPIC_017_ECO"
    assert zapier["card"] == "S1-01"
    assert zapier["source"] == "eos"
    assert json.loads(zapier["metadata_json"]) == {"count": 2, "priority": "high"}

    ifttt = cns_webhooks.format_payload("ifttt", base)
    assert ifttt == {
        "value1": "[EOS] needs_human_decision",
        "value2": "Review Gate G1",
        "value3": "demo-repo/EPIC_017_ECO/S1-01",
    }

    slack = cns_webhooks.format_payload("slack", base)
    assert "needs_human_decision" in slack["text"]
    assert "Review Gate G1" in slack["text"]
    assert isinstance(slack["blocks"], list) and len(slack["blocks"]) == 2

    discord = cns_webhooks.format_payload("discord", base)
    assert "needs_human_decision" in discord["content"]
    assert "Review Gate G1" in discord["content"]
    assert len(discord["content"]) <= 2000

    with pytest.raises(cns_webhooks.WebhookValidationError):
        cns_webhooks.format_payload("xmlrpc", base)


def test_sign_payload_hmac_sha256() -> None:
    body = b'{"event":"paused","summary":"Hold"}'
    secret = "super-secret-signing-key"
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    assert cns_webhooks.sign_payload(body, secret) == expected


def test_dispatch_event_zero_network_when_unconfigured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)

    repo = tmp_path / "repo"
    repo.mkdir()

    def _fail_if_called(*args, **kwargs):
        raise AssertionError("Network or DNS must NOT be called when webhooks are unconfigured")

    monkeypatch.setattr(cns_webhooks.socket, "getaddrinfo", _fail_if_called)
    monkeypatch.setattr(cns_webhooks.urllib.request, "OpenerDirector", _fail_if_called)

    res = cns_webhooks.dispatch_event(repo, "paused", summary="Paused")
    assert res["ok"] is True
    assert res["enabled"] is False
    assert res["dispatched"] == 0
    assert res["results"] == []
    assert not cns_webhooks.webhook_log_path(repo).exists()


def test_dispatch_event_dry_run_and_status_and_log_permissions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.setenv("CNS_TEST_HMAC_KEY", "test-hmac-secret")

    repo = tmp_path / "repo"
    repo.mkdir()
    cfg_path = repo / ".eos-local" / "webhooks.yaml"
    cfg_path.parent.mkdir(parents=True)
    secret_path_token = "SECRET_PATH_TOKEN_ABC123"
    cfg_path.write_text(
        f"""
schema_version: 1
enabled: true
targets:
  - id: zapier-main
    url: https://hooks.zapier.com/hooks/catch/999/{secret_path_token}/?api_key=SECRET_QUERY_VAL
    format: zapier
    events: [needs_human_decision, paused]
    secret_env: CNS_TEST_HMAC_KEY
    enabled: true
  - id: disabled-hook
    url: https://discord.com/api/webhooks/111/DISABLED_SECRET
    format: discord
    events: [paused]
    enabled: false
""".lstrip(),
        encoding="utf-8",
    )

    # Dry-run must make ZERO DNS/network calls
    def _fail_network(*args, **kwargs):
        raise AssertionError("dry_run must not make DNS or network calls")

    monkeypatch.setattr(cns_webhooks.socket, "getaddrinfo", _fail_network)

    res = cns_webhooks.dispatch_event(
        repo,
        "paused",
        epic="EPIC_017_ECO",
        card="S1-01",
        actor="owner",
        summary="Paused for review",
        dry_run=True,
    )
    assert res["ok"] is True
    assert res["dry_run"] is True
    assert res["dispatched"] == 1
    assert len(res["results"]) == 1
    item = res["results"][0]
    assert item["target_id"] == "zapier-main"
    assert item["status"] == "dry_run"
    assert item["signed"] is True
    assert secret_path_token not in item["redacted_url"]
    assert "SECRET_QUERY_VAL" not in item["redacted_url"]
    assert item["payload"]["event"] == "paused"

    log_file = cns_webhooks.webhook_log_path(repo)
    assert log_file.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(log_file.stat().st_mode) == 0o600

    log_text = log_file.read_text(encoding="utf-8")
    assert secret_path_token not in log_text
    assert "SECRET_QUERY_VAL" not in log_text
    assert "test-hmac-secret" not in log_text

    # webhooks_status makes zero network calls and exposes zero secrets
    status = cns_webhooks.webhooks_status(repo)
    assert status["enabled"] is True
    assert status["source"] == "repo_local"
    assert len(status["targets"]) == 2
    assert status["targets"][0]["has_secret_env"] is True
    assert status["targets"][0]["secret_env_set"] is True
    assert status["targets"][1]["has_secret_env"] is False
    assert status["targets"][1]["secret_env_set"] is False
    status_json = json.dumps(status)
    assert secret_path_token not in status_json
    assert "DISABLED_SECRET" not in status_json
    assert "test-hmac-secret" not in status_json
    assert status["deliveries"]["total"] == 1
    assert status["deliveries"]["dry_run"] == 1
    assert status["deliveries"]["ok"] == 0
    assert status["deliveries"]["error"] == 0
    assert status["deliveries"]["last_delivery_at"] is not None


def test_dispatch_event_with_mock_http_server_and_hmac_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    signing_secret = "local-server-hmac-secret"
    monkeypatch.setenv("CNS_LOCAL_HOOK_SECRET", signing_secret)

    received: list[dict[str, object]] = []

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            received.append({
                "path": self.path,
                "body": body,
                "signature": self.headers.get("X-SwarmCNS-Signature-256"),
                "event": self.headers.get("X-EOS-Event"),
                "content_type": self.headers.get("Content-Type"),
            })
            self.send_response(202)
            self.end_headers()
            self.wfile.write(b'{"accepted":true}')

        def log_message(self, format: str, *args) -> None:
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        repo = tmp_path / "repo"
        repo.mkdir()
        cfg_path = repo / ".eos-local" / "webhooks.yaml"
        cfg_path.parent.mkdir(parents=True)
        cfg_path.write_text(
            f"""
schema_version: 1
enabled: true
targets:
  - id: local-srv
    url: https://hooks.example.test/catch/secret-token-xyz
    format: generic
    events: [sentinel_ready]
    secret_env: CNS_LOCAL_HOOK_SECRET
""".lstrip(),
            encoding="utf-8",
        )

        # Route the https:// request to our local ThreadingHTTPServer via custom opener
        _mock_public_dns(monkeypatch, "93.184.216.34")

        class _ForwardingOpener:
            def open(self, req: urllib.request.Request, timeout: float = 10.0):
                parsed = urllib.parse.urlsplit(req.full_url)
                local_url = f"http://127.0.0.1:{port}{parsed.path}"
                fwd = urllib.request.Request(
                    local_url,
                    data=req.data,
                    headers=dict(req.header_items()),
                    method=req.get_method(),
                )
                direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                return direct.open(fwd, timeout=timeout)

        res = cns_webhooks.dispatch_event(
            repo,
            "sentinel_ready",
            epic="EPIC_017_ECO",
            card="S1-01",
            actor="coordinator",
            summary="Sentinel READY",
            metadata={"head_sha": "abc123"},
            opener=_ForwardingOpener(),
        )
        assert res["ok"] is True, res
        assert res["dispatched"] == 1
        assert res["results"][0]["http_status"] == 202
        assert res["results"][0]["signed"] is True

        assert len(received) == 1
        rec = received[0]
        body_bytes = rec["body"]
        assert isinstance(body_bytes, bytes)
        expected_sig = "sha256=" + hmac.new(
            signing_secret.encode("utf-8"), body_bytes, hashlib.sha256
        ).hexdigest()
        assert rec["signature"] == expected_sig
        assert rec["event"] == "sentinel_ready"
        parsed_body = json.loads(body_bytes.decode("utf-8"))
        assert parsed_body["event"] == "sentinel_ready"
        assert parsed_body["epic"] == "EPIC_017_ECO"
        assert parsed_body["card"] == "S1-01"
        assert parsed_body["metadata"] == {"head_sha": "abc123"}
    finally:
        server.shutdown()
        server.server_close()


def test_dispatch_event_fail_safe_http_error_and_redaction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    _mock_public_dns(monkeypatch, "93.184.216.34")

    repo = tmp_path / "repo"
    repo.mkdir()
    cfg_path = repo / ".eos-local" / "webhooks.yaml"
    cfg_path.parent.mkdir(parents=True)
    secret_url = "https://hooks.example.com/services/SECRET_TOKEN_999?key=SECRET_Q"
    cfg_path.write_text(
        f"""
schema_version: 1
enabled: true
targets:
  - id: failing-hook
    url: {secret_url}
    format: slack
    events: [budget_exceeded]
""".lstrip(),
        encoding="utf-8",
    )

    class _FailingOpener:
        def open(self, req: urllib.request.Request, timeout: float = 10.0):
            raise urllib.error.HTTPError(req.full_url, 502, "Bad Gateway", {}, None)

    # Default raise_on_error=False must NOT raise
    res = cns_webhooks.dispatch_event(
        repo,
        "budget_exceeded",
        summary="Cap hit",
        opener=_FailingOpener(),
    )
    assert res["ok"] is False
    assert res["dispatched"] == 1
    err_item = res["results"][0]
    assert err_item["status"] == "error"
    assert err_item["http_status"] == 502
    assert "SECRET_TOKEN_999" not in (err_item["error"] or "")
    assert "SECRET_Q" not in (err_item["error"] or "")

    # Log must also have zero secret token leakage
    log_text = cns_webhooks.webhook_log_path(repo).read_text(encoding="utf-8")
    assert "SECRET_TOKEN_999" not in log_text
    assert "SECRET_Q" not in log_text

    status = cns_webhooks.webhooks_status(repo)
    assert status["deliveries"]["total"] == 1
    assert status["deliveries"]["error"] == 1

    # Explicit raise_on_error=True raises WebhookDeliveryError
    with pytest.raises(cns_webhooks.WebhookDeliveryError):
        cns_webhooks.dispatch_event(
            repo,
            "budget_exceeded",
            summary="Cap hit",
            raise_on_error=True,
            opener=_FailingOpener(),
        )


def test_dispatch_failsafe_on_symlink_log_and_non_json_metadata(tmp_path: Path) -> None:
    repo = tmp_path / "repo_failsafe"
    repo.mkdir()
    cfg_dir = repo / ".eos-local"
    cfg_dir.mkdir()
    (cfg_dir / "webhooks.yaml").write_text(
        """
schema_version: 1
enabled: true
targets:
  - id: zapier-hook
    url: https://hooks.zapier.com/hooks/catch/999/secret/
    format: zapier
    events: [custom]
""".lstrip(),
        encoding="utf-8",
    )
    # Symlinked webhook_log.jsonl must NOT leak WebhookDeliveryError when raise_on_error=False
    outside = tmp_path / "outside.log"
    outside.write_text("", encoding="utf-8")
    (cfg_dir / "webhook_log.jsonl").symlink_to(outside)

    res = cns_webhooks.dispatch_event(
        repo,
        "custom",
        summary="Non-JSON metadata & symlinked log",
        metadata={"path_obj": Path("/tmp/sample"), "tags_set": {"a", "b"}},
        dry_run=True,
        raise_on_error=False,
    )
    assert res["ok"] is True
    assert res["dispatched"] == 1
    assert outside.read_text(encoding="utf-8") == ""

    # With raise_on_error=True, symlinked log raises WebhookDeliveryError
    with pytest.raises(cns_webhooks.WebhookDeliveryError):
        cns_webhooks.dispatch_event(
            repo,
            "custom",
            summary="Symlinked log strict",
            dry_run=True,
            raise_on_error=True,
        )
