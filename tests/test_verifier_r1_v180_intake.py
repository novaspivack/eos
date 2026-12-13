"""Regression tests for Cold @verifier-v18-r1 intake, reflex, MCP, and Dashboard UI fixes.

Covers:
  - P0-1: Path traversal / arbitrary .md write via unvalidated new_id (cns_intake + cns_site)
  - P1-1: Cloudflare HMAC envelope bypass & unsigned outer-field substitution (cns_intake)
  - P1-2: Spoofable Authentication-Results via Worker header join & non-fail-closed SPF/DMARC
  - P1-5: Unauthenticated MCP/CLI sender spoofing & require_0600=False fallback in cns_reflex
  - P2-1: Repo-path & exc.details leakage in inbox_only MCP error responses
  - P2-2: route_intake_card() TOCTOU race & missing .gitignore/tracked check on markdown-dir fallback
  - P2-4: Dashboard #1 Inbox Triage Drawer invalid stage "S0"
"""

from __future__ import annotations

import hashlib
import hmac
import http.client
import io
import json
import os
from pathlib import Path
import re
import shutil
import site
import subprocess
import sys
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_intake  # noqa: E402
import cns_mcp  # noqa: E402
import cns_privacy  # noqa: E402
import cns_reflex  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "r1-intake-repo", *, extra_cfg: str = "") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    (repo / ".gitignore").write_text(
        ".cns-local/\n.cns-board/\n.eos-local/\n.eos-board/\ninternal/private/\nprivate-epics/\n",
        encoding="utf-8",
    )
    (repo / "eos").mkdir(exist_ok=True)
    base_cfg = (
        f"repo_id: {name}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
        "security:\n  protected_paths:\n    - secrets/\n"
    )
    (repo / "eos" / "cns_repo_config.yaml").write_text(base_cfg + extra_cfg, encoding="utf-8")
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _create_epic(repo: Path, rel_path: str, epic_id: str, *, private: bool = False) -> Path:
    ep_dir = repo / rel_path
    epic_mod.init_epic(ep_dir, epic_id, f"{epic_id} Title", light=False)
    if private:
        ep_md = ep_dir / "_cns" / "EPIC.md"
        txt = ep_md.read_text(encoding="utf-8")
        txt = txt.replace("---\n\n", "private: true\nvisibility: private\n---\n\n", 1)
        ep_md.write_text(txt, encoding="utf-8")
    return ep_dir


def _sign_cf_envelope(payload_obj: dict[str, Any], secret: str, ts: int, nonce: str) -> dict[str, Any]:
    payload_str = json.dumps(payload_obj, separators=(",", ":"))
    msg = f"{ts}.{nonce}.{payload_str}".encode("utf-8")
    sig = "sha256=" + hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return {
        "payload": payload_str,
        "signature": sig,
        "timestamp": ts,
        "nonce": nonce,
    }


def _dispatch_http(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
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
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + body_bytes
    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55556), server)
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


# ---------------------------------------------------------------------------
# P0-1: Arbitrary .md write / path traversal via unvalidated new_id
# ---------------------------------------------------------------------------


def test_p0_1_promote_rejects_traversal_and_invalid_new_id(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "p0_1_repo")
    pub_ep = _create_epic(repo, "specs/EPIC_001_PUB", "EPIC_001_PUB", private=False)
    _create_epic(repo, ".eos-local/streams/priv/EPIC_002_PRV", "EPIC_002_PRV", private=True)
    _git(repo, "add", "specs/EPIC_001_PUB")
    _git(repo, "commit", "-m", "add pub epic")

    drop = cns_intake.create_intake_drop(repo, title="P0-1 traversal test", body="Body", source_channel="cli")
    cid = drop["card_id"]

    bad_ids = [
        "../../../../AGENTS",
        "../outside",
        "sub/S1-01",
        "S1-01\\evil",
        "S1-01\x00evil",
        "not_a_card_id",
        "S1-01.md",
        "D-20261209-01",
    ]
    for bad in bad_ids:
        with pytest.raises(cns_intake.IntakeValidationError):
            cns_intake.promote_intake_card(
                repo,
                card_id=cid,
                to_epic="EPIC_001_PUB",
                visibility="public",
                new_id=bad,
                confirm=True,
            )
        assert not (repo / "AGENTS.md").exists()
        assert not (pub_ep / "_eos" / "outside.md").exists()

    # Defense-in-depth inside _write_transition_card as well
    dest_ep_obj = epic_mod.load_epic(pub_ep)
    with pytest.raises(cns_intake.IntakeValidationError):
        cns_intake._write_transition_card(
            dest_ep_obj,
            target_id="../../ESCAPE",
            title="Escape",
            stage="S1",
            status="todo",
            lane=None,
            gate=None,
            stream=None,
            visibility="public",
            tags=[],
            scope_txt="",
            acc_txt="",
            kf_txt="",
            hist_entry="test",
            extra_meta={},
        )
    assert not (pub_ep / "ESCAPE.md").exists()

    # HTTP /api/inbox/promote rejects bad new_id with HTTP 400 and allows valid new_id
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=False, epic_mod=epic_mod)
    try:
        _, html = _dispatch_http(srv, "GET", "/")
        m = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html, re.DOTALL)
        assert m
        csrf = json.loads(m.group(1))["csrf_token"]
        for bad in ("../../../../AGENTS", "sub/S1-02", "BAD_ID", 123):
            st, payload = _dispatch_http(
                srv,
                "POST",
                "/api/inbox/promote",
                headers={"X-SwarmCNS-CSRF": csrf},
                body_json={
                    "card_id": cid,
                    "to_epic": "EPIC_002_PRV",
                    "stage": "S1",
                    "new_id": bad,
                    "confirm": True,
                },
            )
            assert st == 400, (bad, payload)
            assert payload["error"] == "invalid_selector"

        # Positive: valid explicit new_id succeeds
        st_ok, ok_payload = _dispatch_http(
            srv,
            "POST",
            "/api/inbox/promote",
            headers={"X-SwarmCNS-CSRF": csrf},
            body_json={
                "card_id": cid,
                "to_epic": "EPIC_002_PRV",
                "stage": "S1",
                "new_id": "S1-09",
                "confirm": True,
            },
        )
        assert st_ok == 200, ok_payload
        assert ok_payload["result"]["dest_card_id"] == "S1-09"
        assert (repo / ".eos-local" / "streams" / "priv" / "EPIC_002_PRV" / "_cns" / "work" / "S1-09.md").is_file()
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# P1-1: Cloudflare HMAC envelope required & signed-payload-only ingestion
# ---------------------------------------------------------------------------


def test_p1_1_cloudflare_hmac_required_and_signed_payload_authoritative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path, "p1_1_repo")
    secret = "p1-1-super-secret"
    monkeypatch.setenv("TEST_CF_SECRET", secret)
    cfg_path = repo / ".eos-local" / "inbox_bridge.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        yaml.safe_dump({
            "expected_recipient_alias": "nova+cns-inbox-eos@example.com",
            "expected_repo_slug": "eos",
            "sender_allowlist": ["trusted@example.com"],
            "hmac_secret_env": "TEST_CF_SECRET",
            "replay_window_seconds": 300,
        }),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)

    now_ts = 1765280000
    signed_good = {
        "source_channel": "email_cloudflare",
        "sender": "trusted@example.com",
        "recipient": "nova+cns-inbox-eos@example.com",
        "subject": "Signed Real Subject",
        "message_id": "<signed-real-1@example.com>",
        "authentication_results": ["mx.cloudflare.net; dkim=pass; spf=pass; dmarc=pass"],
        "body": "Signed Real Body",
    }
    signed_bad_auth = {
        "source_channel": "email_cloudflare",
        "sender": "trusted@example.com",
        "recipient": "nova+cns-inbox-eos@example.com",
        "subject": "Signed Failing Auth",
        "message_id": "<signed-bad-auth@example.com>",
        "authentication_results": ["mx.cloudflare.net; dkim=fail; spf=pass"],
        "body": "Should fail auth despite outer pass",
    }

    records = [
        # 0: Missing hmac_envelope on email_cloudflare -> MUST fail closed
        {
            "source_channel": "email_cloudflare",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Missing Envelope",
            "message_id": "<missing-env@example.com>",
            "authentication_results": "dkim=pass; spf=pass",
            "body": "Must be rejected",
        },
        # 1: Null hmac_envelope on email_cloudflare -> MUST fail closed
        {
            "source_channel": "email_cloudflare",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Null Envelope",
            "message_id": "<null-env@example.com>",
            "authentication_results": "dkim=pass; spf=pass",
            "body": "Must be rejected",
            "hmac_envelope": None,
        },
        # 2: Valid hmac_envelope for signed_bad_auth, but unsigned outer fields claim dkim=pass -> MUST fail closed
        {
            "source_channel": "email_cloudflare",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Outer Spoofed Pass",
            "message_id": "<outer-spoof-auth@example.com>",
            "authentication_results": "dkim=pass; spf=pass; dmarc=pass",
            "body": "Outer spoofed body",
            "hmac_envelope": _sign_cf_envelope(signed_bad_auth, secret, now_ts, "nonce-bad-auth"),
        },
        # 3: Valid hmac_envelope for signed_good, with unsigned outer subject/body/sender substitution -> MUST ingest ONLY signed fields!
        {
            "source_channel": "email_cloudflare",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "UNSIGNED OUTER EVIL SUBJECT",
            "message_id": "<outer-spoof-id@example.com>",
            "authentication_results": "dkim=pass; spf=pass",
            "body": "UNSIGNED OUTER EVIL BODY",
            "hmac_envelope": _sign_cf_envelope(signed_good, secret, now_ts, "nonce-good-1"),
        },
        # 4: Positive email_gmail record (non-Cloudflare) without hmac_envelope still succeeds
        {
            "source_channel": "email_gmail",
            "sender": "trusted@example.com",
            "recipient": "nova+cns-inbox-eos@example.com",
            "subject": "Gmail Pull Drop",
            "message_id": "<gmail-1@example.com>",
            "authentication_results": "mx.google.com; dkim=pass; spf=pass",
            "body": "Valid Gmail body",
        },
    ]

    jf = tmp_path / "cf_p1_1.json"
    jf.write_text(json.dumps(records), encoding="utf-8")
    res = cns_intake.sync_email_inbox(repo, from_json=jf, now_ts=float(now_ts))
    assert res["counts"] == {"total": 5, "ingested": 2, "rejected": 3}
    assert [r["decision"] for r in res["rejected"]] == [
        "deny_auth_failed",
        "deny_auth_failed",
        "deny_auth_failed",
    ]

    cf_card = epic_mod.parse_card(Path(res["ingested"][0]["path"]))
    assert cf_card.title == "Signed Real Subject"
    assert "Signed Real Body" in cf_card.body
    assert "UNSIGNED OUTER EVIL" not in cf_card.title
    assert "UNSIGNED OUTER EVIL" not in cf_card.body
    assert cf_card.meta["source_ref"] == "<signed-real-1@example.com>"


# ---------------------------------------------------------------------------
# P1-2: Worker Authentication-Results array & fail-closed SPF/DMARC picking
# ---------------------------------------------------------------------------


def test_p1_2_worker_auth_array_and_fail_closed_spf_dmarc() -> None:
    # 1. Fail-closed picking across dkim, spf, and dmarc
    for token in ("fail", "softfail", "permerror", "temperror"):
        ok_spf, v_spf = cns_intake.verify_email_auth(f"mx.example; dkim=pass; spf={token}; spf=pass")
        assert v_spf["spf"] == token
        assert ok_spf is False  # dmarc=none and spf failed closed

        ok_dmarc, v_dmarc = cns_intake.verify_email_auth(f"mx.example; dkim=pass; dmarc={token}; dmarc=pass")
        assert v_dmarc["dmarc"] == token
        assert ok_dmarc is False

        ok_both, v_both = cns_intake.verify_email_auth(
            f"mx.example; dkim=pass; spf={token}; spf=pass; dmarc={token}; dmarc=pass"
        )
        assert v_both["spf"] == token and v_both["dmarc"] == token
        assert ok_both is False

    # Valid pass still passes, and spoofed lower header still ignored
    ok_good, v_good = cns_intake.verify_email_auth([
        "mx.cloudflare.net; dkim=pass; spf=pass; dmarc=pass",
        "spoofed.relay; dkim=fail; spf=fail",
    ])
    assert ok_good is True and v_good == {"dkim": "pass", "spf": "pass", "dmarc": "pass"}

    # 2. worker.js extractHeadersAndBody emits authentication_results as an array (never .join("; "))
    worker_path = ROOT / "examples" / "integrations" / "cloudflare-email-to-cns-inbox" / "worker.js"
    worker_src = worker_path.read_text(encoding="utf-8")
    assert "authResults.join(" not in worker_src

    node_bin = shutil.which("node")
    if node_bin:
        test_js = (
            "const fs = require('fs');\n"
            f"let src = fs.readFileSync({json.dumps(str(worker_path))}, 'utf8');\n"
            "src = src.replace(/export\\s+(async\\s+)?function/g, '$1function').replace(/export default[\\s\\S]*$/, '');\n"
            "eval(src);\n"
            "const raw = 'Authentication-Results: mx.cf; dkim=fail; spf=fail\\r\\n"
            "Authentication-Results: spoof.evil; dkim=pass; spf=pass\\r\\n\\r\\nHello';\n"
            "const res = extractHeadersAndBody(new TextEncoder().encode(raw));\n"
            "console.log(JSON.stringify(res));\n"
        )
        proc = subprocess.run([node_bin, "-e", test_js], capture_output=True, text=True, check=True)
        parsed = json.loads(proc.stdout)
        assert isinstance(parsed["authResults"], list)
        assert parsed["authResults"] == ["mx.cf; dkim=fail; spf=fail", "spoof.evil; dkim=pass; spf=pass"]
        ok_worker, v_worker = cns_intake.verify_email_auth(parsed["authResults"])
        assert ok_worker is False and v_worker["dkim"] == "fail"


# ---------------------------------------------------------------------------
# P1-5: cns_reflex blocks MCP/CLI sender spoofing, omitted auto_dispatch, & 0644 config
# ---------------------------------------------------------------------------


def test_p1_5_reflex_auto_route_requires_authenticated_email_explicit_auto_dispatch_and_0600(
    tmp_path: Path,
) -> None:
    comp_dir = "internal/private/COMPETITORS/EPIC_001_CMP"
    watch_dir = "internal/private/WATCHLIST/EPIC_002_WCH"
    extra_cfg = (
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    path: specs\n"
        "  - id: competitors\n"
        "    title: Competitors\n"
        "    kind: epic_stream\n"
        "    category: competitors\n"
        f"    path: {comp_dir}\n"
        "    private: true\n"
        "    auto_dispatch: false\n"
        "  - id: watchlist\n"
        "    title: Watchlist No AutoDispatch\n"
        "    kind: epic_stream\n"
        "    category: watchlist\n"
        f"    path: {watch_dir}\n"
        "    private: true\n"
    )
    repo = _init_git_repo(tmp_path, "p1_5_repo", extra_cfg=extra_cfg)
    _create_epic(repo, comp_dir, "EPIC_001_CMP", private=True)
    _create_epic(repo, watch_dir, "EPIC_002_WCH", private=True)

    # Stream without explicit `auto_dispatch: false` must be rejected by helper
    assert cns_reflex._is_non_code_allowlisted_intel_stream({
        "id": "competitors", "category": "competitors", "kind": "epic_stream"
    }) is False
    assert cns_reflex._is_non_code_allowlisted_intel_stream({
        "id": "competitors", "category": "competitors", "kind": "epic_stream", "auto_dispatch": True
    }) is False
    assert cns_reflex._is_non_code_allowlisted_intel_stream({
        "id": "competitors", "category": "competitors", "kind": "epic_stream", "auto_dispatch": False
    }) is True

    # Write insecure 0644 inbox_bridge.yaml (no intel_sender_allowlist in reflex.yaml -> fallback test)
    bridge_cfg = repo / ".eos-local" / "inbox_bridge.yaml"
    bridge_cfg.parent.mkdir(parents=True, exist_ok=True)
    bridge_cfg.write_text(yaml.safe_dump({"sender_allowlist": ["analyst@trusted.example"]}), encoding="utf-8")
    os.chmod(bridge_cfg, 0o644)
    (repo / ".eos-local" / "reflex.yaml").write_text(
        yaml.safe_dump({"auto_route_allowlisted_intel": True}),
        encoding="utf-8",
    )

    d_mcp = cns_intake.create_intake_drop(
        repo,
        title="Competitor spoof via MCP",
        body="Body",
        source_channel="mcp",
        sender="analyst@trusted.example",
        suggested_stream="competitors",
    )
    d_cli = cns_intake.create_intake_drop(
        repo,
        title="Competitor spoof via CLI",
        body="Body",
        source_channel="cli",
        sender="analyst@trusted.example",
        suggested_stream="competitors",
    )
    d_omit = cns_intake.create_intake_drop(
        repo,
        title="Watchlist omitted auto_dispatch",
        body="Body",
        source_channel="email_gmail",
        sender="analyst@trusted.example",
        suggested_stream="watchlist",
    )
    d_email = cns_intake.create_intake_drop(
        repo,
        title="Competitor legit email drop",
        body="Body",
        source_channel="email_cloudflare",
        sender="analyst@trusted.example",
        suggested_stream="competitors",
    )

    # With 0644 bridge_cfg, even d_email must NOT auto-route (require_0600=True fails closed)
    res_insecure = cns_reflex.evaluate_reflexes(repo, dry_run=False)
    sugs_1 = {s["card_id"]: s for s in res_insecure["inbox_suggestions"]}
    assert sugs_1[d_mcp["card_id"]]["action_taken"] == "suggest_only"
    assert sugs_1[d_cli["card_id"]]["action_taken"] == "suggest_only"
    assert sugs_1[d_omit["card_id"]]["action_taken"] == "suggest_only"
    assert sugs_1[d_email["card_id"]]["action_taken"] == "suggest_only"

    # Fix bridge_cfg mode to 0600 -> ONLY d_email auto-routes; mcp/cli/omitted-auto_dispatch stay suggest_only
    os.chmod(bridge_cfg, 0o600)
    res_secure = cns_reflex.evaluate_reflexes(repo, dry_run=False)
    sugs_2 = {s["card_id"]: s for s in res_secure["inbox_suggestions"]}
    assert sugs_2[d_mcp["card_id"]]["action_taken"] == "suggest_only"
    assert sugs_2[d_mcp["card_id"]]["auto_routed"] is False
    assert sugs_2[d_cli["card_id"]]["action_taken"] == "suggest_only"
    assert sugs_2[d_cli["card_id"]]["auto_routed"] is False
    assert sugs_2[d_omit["card_id"]]["action_taken"] == "suggest_only"
    assert sugs_2[d_omit["card_id"]]["auto_routed"] is False
    assert sugs_2[d_email["card_id"]]["action_taken"] == "auto_routed_intel"
    assert sugs_2[d_email["card_id"]]["auto_routed"] is True


# ---------------------------------------------------------------------------
# P2-1: Repo-path & exc.details scrubbed in inbox_only MCP error responses
# ---------------------------------------------------------------------------


def test_p2_1_inbox_only_mcp_scrubs_repo_paths_and_drops_details(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_git_repo(tmp_path, "p2_1_repo")
    # Remove .gitignore entry so PrivacyPolicyError triggers with path-bearing exc.details
    (repo / ".gitignore").write_text(".eos-board/\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "drop eos-local gitignore")

    srv_inb = cns_mcp.EosMcpServer(repo, profile="inbox_only", agent="ext-bot")
    resp = srv_inb.handle_message({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "cns_intake_add",
            "arguments": {"title": "Leak check", "body": "Body"},
        },
    })
    res = resp["result"]
    assert res["isError"] is True
    err = json.loads(res["content"][0]["text"])
    assert err["error_type"] == "PrivacyPolicyError"
    assert "details" not in err
    assert str(repo) not in json.dumps(err)

    # Also test an exception whose message embeds repo_root and another absolute host path
    def _boom(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise cns_intake.IntakeValidationError(
            f"Broken config at {repo}/.eos-local/inbox.yaml and /etc/secret/key.pem"
        )

    monkeypatch.setattr(cns_intake, "create_intake_drop", _boom)
    resp2 = srv_inb.handle_message({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "cns_intake_add",
            "arguments": {"title": "Abs path check", "body": "Body"},
        },
    })
    err2 = json.loads(resp2["result"]["content"][0]["text"])
    assert str(repo) not in err2["message"]
    assert "/etc/secret/key.pem" not in err2["message"]
    assert "<redacted-path>" in err2["message"]


# ---------------------------------------------------------------------------
# P2-2: route_intake_card() TOCTOU race & markdown-directory .gitignore check
# ---------------------------------------------------------------------------


def test_p2_2_route_intake_card_toctou_and_markdown_dir_privacy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    extra_cfg = (
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    path: specs\n"
        "  - id: notes_unignored\n"
        "    title: Unignored Private Notes\n"
        "    kind: markdown_dir\n"
        "    category: notes\n"
        "    path: unignored-notes\n"
        "    private: true\n"
        "  - id: notes_tracked\n"
        "    title: Tracked Private Notes\n"
        "    kind: markdown_dir\n"
        "    category: notes\n"
        "    path: tracked-notes\n"
        "    private: true\n"
        "  - id: notes_safe\n"
        "    title: Safe Private Notes\n"
        "    kind: markdown_dir\n"
        "    category: notes\n"
        "    path: internal/private/notes\n"
        "    private: true\n"
    )
    repo = _init_git_repo(tmp_path, "p2_2_repo", extra_cfg=extra_cfg)
    (repo / "tracked-notes").mkdir(parents=True, exist_ok=True)
    (repo / "tracked-notes" / "existing.md").write_text("# existing\n", encoding="utf-8")
    _git(repo, "add", "tracked-notes/existing.md")
    _git(repo, "commit", "-m", "track note")

    d1 = cns_intake.create_intake_drop(repo, title="Private note 1", body="Secret", source_channel="cli")
    cid1 = d1["card_id"]

    # 1. Markdown-dir private stream NOT in .gitignore -> blocked
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_unig:
        cns_intake.route_intake_card(repo, card_id=cid1, to_stream="notes_unignored")
    assert exc_unig.value.decision == "block_private_not_gitignored"
    assert not (repo / "unignored-notes" / f"{cid1}.md").exists()

    # 2. Markdown-dir private stream with tracked files -> blocked
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_trk:
        cns_intake.route_intake_card(repo, card_id=cid1, to_stream="notes_tracked")
    assert exc_trk.value.decision in ("block_private_staged_or_tracked", "block_private_not_gitignored")
    assert not (repo / "tracked-notes" / f"{cid1}.md").exists()

    # 3. TOCTOU race: source card gets claimed after initial read but before lock body runs
    orig_lock = epic_mod.epic_lock
    src_path = Path(d1["path"])
    raced = {"done": False}

    def _raced_lock(ep: Any):
        if not raced["done"] and ep.root.resolve() == cns_intake.resolve_triage_inbox_epic_dir(repo).resolve():
            raced["done"] = True
            txt = src_path.read_text(encoding="utf-8")
            src_path.write_text(txt.replace("agent: null", "agent: racing-worker", 1), encoding="utf-8")
        return orig_lock(ep)

    monkeypatch.setattr(epic_mod, "epic_lock", _raced_lock)
    with pytest.raises(epic_mod.CardClaimedError):
        cns_intake.route_intake_card(repo, card_id=cid1, to_stream="notes_safe")
    assert not (repo / "internal" / "private" / "notes" / f"{cid1}.md").exists()

    # Restore unclaimed state and verify clean route succeeds & renders src_ep
    monkeypatch.setattr(epic_mod, "epic_lock", orig_lock)
    src_path.write_text(src_path.read_text(encoding="utf-8").replace("agent: racing-worker", "agent: null", 1), encoding="utf-8")
    ok_res = cns_intake.route_intake_card(repo, card_id=cid1, to_stream="notes_safe", note="Verified safe")
    assert ok_res["ok"] is True
    assert Path(ok_res["dest_path"]).is_file()
    assert epic_mod.parse_card(src_path).status == "dropped"


# ---------------------------------------------------------------------------
# P2-4: Dashboard #1 Inbox Triage Drawer stages exclude invalid "S0"
# ---------------------------------------------------------------------------


def test_p2_4_inbox_triage_drawer_uses_valid_stages_without_s0() -> None:
    app_js = (FRAMEWORK / "site_assets" / "app.js").read_text(encoding="utf-8")
    fn_match = re.search(
        r"function renderInboxTriagePanelHtml\(it, snap\)\s*\{[\s\S]*?const stages = (\[[^\]]+\]);",
        app_js,
    )
    assert fn_match, "renderInboxTriagePanelHtml stages array not found"
    stages_literal = fn_match.group(1)
    assert '"S0"' not in stages_literal
    assert stages_literal == '["S1", "S2", "S3", "BUG"]'
