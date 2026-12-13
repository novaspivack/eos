"""Tests for EOS v1.9.4 S3-02:
14-Language RTL Dashboard Settings -> Models & AI (Simple/Advanced Routing,
Ordered Fallback Chains, 1-Click Test Connection, IDE-31 Advisories),
Audit -> Governance External Skill Proposals Approval UI, and Backend APIs.
"""

from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
import re
import shutil
import site
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_llm_router  # noqa: E402
import cns_site  # noqa: E402
import cns_skills  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)
EXPECTED_LOCALES = (
    "en", "es", "fr", "de", "pt", "ja", "zh", "zh-TW", "ar", "ko", "hi", "it", "nl", "he",
)
COMMIT_SHA_A = "a" * 40
COMMIT_SHA_B = "b" * 40
MIT_LICENSE_TEXT = (
    "MIT License\n\n"
    "Permission is hereby granted, free of charge, to any person obtaining a copy "
    "of this software and associated documentation files (the \"Software\"), to deal "
    "in the Software without restriction, including without limitation the rights "
    "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell "
    "copies of the Software, subject to the following conditions:\n\n"
    "THE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND.\n"
)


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
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MCP_CLIENT", raising=False)
    monkeypatch.delenv("CNS_ACTOR_KIND", raising=False)
    monkeypatch.delenv("CNS_CHAT_PROVIDER", raising=False)
    monkeypatch.delenv("CNS_CHAT_MODEL", raising=False)
    monkeypatch.delenv("CNS_CHAT_BASE_URL", raising=False)
    monkeypatch.delenv("CNS_CHAT_API_KEY_ENV", raising=False)
    monkeypatch.delenv("CNS_ROUTER_PROFILE", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    cns_llm_router.reset_circuit_breakers()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host: str | None = None,
) -> tuple[int, dict[str, Any]]:
    port = server.server_address[1]
    raw_bytes = b""
    req_hdrs = {"Host": host if host is not None else f"127.0.0.1:{port}"}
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
    return resp.status, {"raw": resp_body.decode("utf-8", errors="replace")}


def _make_repo(tmp_path: Path, *, with_trusted_catalog: bool = True) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-chat/\n", encoding="utf-8")
    (repo / "eos").mkdir()
    cfg: dict[str, Any] = {
        "repo_id": "models-skills-ui-repo",
        "approval_authority": "Owner",
        "worktree": {"enabled": False},
        "validate": {"worktree_check": False},
        "streams": [
            {
                "id": "epics",
                "title": "Epics",
                "kind": "epic_stream",
                "stream_kind": "delivery_epic",
                "path": "specs",
                "card_id_prefix": "S1",
            },
        ],
    }
    if with_trusted_catalog:
        cfg["skills"] = {
            "external_discovery_enabled": True,
            "trusted_catalogs": [
                {
                    "id": "trusted-curated",
                    "repo": "example-org/agent-skills",
                    "commit_sha": COMMIT_SHA_A,
                    "allow_mandated_agent_constrained": False,
                },
            ],
        }
    (repo / "eos" / "cns_repo_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Test Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "First Card", "S1")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo


def _run_node(script: str) -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed in test environment")
    proc = subprocess.run(
        [node_bin, "-"],
        input=script,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node exited {proc.returncode}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


def _propose_sample_external_skill(
    repo: Path,
    *,
    name: str = "safe-lint-helper",
    description: str = "Lint helper skill",
    allowed_tools: str = "",
    is_private: bool = False,
) -> dict[str, Any]:
    fm_dict: dict[str, Any] = {
        "name": name,
        "description": description,
        "license": "MIT",
    }
    if allowed_tools:
        fm_dict["allowed-tools"] = allowed_tools
    fm_yaml = yaml.safe_dump(fm_dict, sort_keys=False).strip()
    skill_md = f"---\n{fm_yaml}\n---\n\n# Helper\n\nFollow clean coding practices.\n"
    return cns_skills.propose_external_skill(
        repo,
        repo="example-org/agent-skills",
        commit_sha=COMMIT_SHA_A,
        skill_path=f"skills/{name}",
        skill_md=skill_md,
        license_file={"path": "LICENSE", "content": MIT_LICENSE_TEXT},
        catalog_id="trusted-curated",
        is_private=is_private,
    )


# ---------------------------------------------------------------------------
# 1. Backend APIs: /api/models/config, /api/settings/test-connection, /api/autopilot/status
# ---------------------------------------------------------------------------


def test_models_config_get_post_security_and_zero_secret_echo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_val = "sk-or-v1-" + "AbCdEfGhIjKlMnOpQrStUvWxYz1234567890"
    monkeypatch.setenv("OPENROUTER_API_KEY", secret_val)

    repo = _make_repo(tmp_path)
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic_mod)
    try:
        st_get, body_get = _dispatch(srv_ro, "GET", "/api/models/config")
        assert st_get == 200
        assert body_get["ok"] is True
        assert len(body_get["providers"]) == 12
        assert list(body_get["task_surfaces"]) == list(cns_llm_router.TASK_SURFACES)
        assert body_get["env_presence"]["OPENROUTER_API_KEY"] is True
        assert secret_val not in json.dumps(body_get)

        # Read-only server rejects POST
        st_post_ro, body_post_ro = _dispatch(
            srv_ro,
            "POST",
            "/api/models/config",
            body={"preset": "local_first_3_tier"},
            headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
        )
        assert st_post_ro == 405
        assert body_post_ro["error"] == "read_only_server"
    finally:
        srv_ro.server_close()

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # Bad Host & missing CSRF rejected
        st_host, _ = _dispatch(srv, "POST", "/api/models/config", body={"preset": "local_only"}, headers=hdrs, host="evil.com:8765")
        assert st_host == 403
        st_csrf, _ = _dispatch(srv, "POST", "/api/models/config", body={"preset": "local_only"}, headers={"X-SwarmCNS-CSRF": "wrong"})
        assert st_csrf == 403

        # Raw secret rejected and never echoed
        st_sec, body_sec = _dispatch(
            srv,
            "POST",
            "/api/models/config",
            body={"profiles": {"bad_prof": {"provider": "openrouter", "api_key": secret_val}}},
            headers=hdrs,
        )
        assert st_sec == 400
        assert body_sec["error"] == "raw_secret_forbidden"
        assert secret_val not in json.dumps(body_sec)

        # Preset local_first_3_tier + caps saved to repo .eos-local/models.json
        st_3t, body_3t = _dispatch(
            srv,
            "POST",
            "/api/models/config",
            body={
                "preset": "local_first_3_tier",
                "scope": "repo",
                "caps": {"max_usd_per_day": 5.5, "max_usd_per_card": 1.25, "max_tokens_per_call": 8192},
            },
            headers=hdrs,
        )
        assert st_3t == 200 and body_3t["ok"] is True
        assert body_3t["active_preset"] == "local_first_3_tier"
        assert body_3t["caps"]["max_usd_per_day"] == 5.5
        assert body_3t["caps"]["max_usd_per_card"] == 1.25
        assert secret_val not in json.dumps(body_3t)
        assert (cns_config.resolve_repo_state_dir(repo, ".cns-local") / "models.json").is_file()

        # Autopilot status exposes model_routing summary
        st_ap, body_ap = _dispatch(srv, "GET", "/api/autopilot/status")
        assert st_ap == 200 and body_ap["ok"] is True
        mr = body_ap["model_routing"]
        assert mr["ok"] is True
        assert mr["active_preset"] == "local_first_3_tier"
        assert mr["all_zero_cost"] is False
        assert "headless_worker" in mr["active_paid_surfaces"]
        assert secret_val not in json.dumps(body_ap)

        # scope="clear_repo" resets repo .eos-local/models.json cleanly
        st_clr, body_clr = _dispatch(
            srv,
            "POST",
            "/api/models/config",
            body={"scope": "clear_repo"},
            headers=hdrs,
        )
        assert st_clr == 200 and body_clr["has_repo_models_override"] is False

        # scope="global" succeeds for trusted standalone leader, writes ~/.eos/settings.json['models']
        st_gl, body_gl = _dispatch(
            srv,
            "POST",
            "/api/models/config",
            body={"preset": "local_only", "scope": "global"},
            headers=hdrs,
        )
        assert st_gl == 200
        gpath = Path(os.environ["CNS_GLOBAL_HOME"]) / "settings.json"
        assert gpath.is_file()
        assert json.loads(gpath.read_text(encoding="utf-8"))["models"]["active_preset"] == "local_only"
    finally:
        srv.server_close()

    # Joined multi-user context blocks scope="global" just like POST /api/settings
    cns_trust.update_local_trust_policy(repo, joined_multi_user=True)
    srv_joined = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        st_blk, body_blk = _dispatch(
            srv_joined,
            "POST",
            "/api/models/config",
            body={"preset": "local_only", "scope": "global"},
            headers={"X-SwarmCNS-CSRF": srv_joined.cns_csrf_token},
        )
        assert st_blk == 403
        assert body_blk["error"] == "global_settings_blocked"
    finally:
        srv_joined.server_close()

    # exclude_private=True scrubs repo_root and models_config_path
    srv_priv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=True, epic_mod=epic_mod)
    try:
        st_p, body_p = _dispatch(srv_priv, "GET", "/api/models/config")
        assert st_p == 200
        assert "repo_root" not in body_p
        assert "models_config_path" not in body_p
        assert str(repo) not in json.dumps(body_p)
    finally:
        srv_priv.server_close()


def test_settings_test_connection_ssrf_and_probe_redaction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_val = "sk-or-v1-" + "ZzYyXxWwVvUuTtSsRrQqPpOoNnMm12345678"
    monkeypatch.setenv("OPENROUTER_API_KEY", secret_val)

    repo = _make_repo(tmp_path)
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic_mod)
    try:
        st_ro, _ = _dispatch(
            srv_ro,
            "POST",
            "/api/settings/test-connection",
            body={"profile_config": {"provider": "local"}},
            headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
        )
        assert st_ro == 405
    finally:
        srv_ro.server_close()

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        # Missing CSRF blocked
        st_csrf, _ = _dispatch(srv, "POST", "/api/settings/test-connection", body={"profile_config": {"provider": "local"}})
        assert st_csrf == 403

        # Built-in local succeeds immediately
        st_loc, body_loc = _dispatch(srv, "POST", "/api/settings/test-connection", body={"profile_config": {"provider": "local"}}, headers=hdrs)
        assert st_loc == 200 and body_loc["ok"] is True and body_loc["provider"] == "local"

        # SSRF private/metadata URLs blocked
        for bad_url in (
            "http://169.254.169.254/latest/meta-data",
            "https://10.0.0.5/v1",
            "http://evil.example.com/v1",
        ):
            st_ssrf, body_ssrf = _dispatch(
                srv,
                "POST",
                "/api/settings/test-connection",
                body={"profile_config": {"provider": "openai_compat", "base_url": bad_url}},
                headers=hdrs,
            )
            assert st_ssrf == 400
            assert body_ssrf["ok"] is False

        # Raw secret rejected
        st_raw, body_raw = _dispatch(
            srv,
            "POST",
            "/api/settings/test-connection",
            body={"profile_config": {"provider": "openrouter", "api_key_env": secret_val}},
            headers=hdrs,
        )
        assert st_raw == 400
        assert secret_val not in json.dumps(body_raw)

        # Mocked error from provider never leaks secret
        def _mock_dispatch(*args: Any, **kwargs: Any) -> dict[str, Any]:
            return {"ok": False, "error_code": "http_401", "error": f"Bad key {secret_val}"}

        monkeypatch.setattr(cns_llm_router, "_dispatch_provider_http", _mock_dispatch)
        st_red, body_red = _dispatch(
            srv,
            "POST",
            "/api/settings/test-connection",
            body={"profile_config": {"provider": "openrouter", "model": "openai/gpt-4.1-mini", "api_key_env": "OPENROUTER_API_KEY"}},
            headers=hdrs,
        )
        assert st_red == 200
        assert body_red["ok"] is False
        assert secret_val not in json.dumps(body_red)
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 2. Governance State & External Skill Proposals Decision API
# ---------------------------------------------------------------------------


def test_governance_external_skill_proposals_and_toctou_decide(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, with_trusted_catalog=True)
    pub_prop = _propose_sample_external_skill(repo, name="public-helper", description="Public helper")
    con_prop = _propose_sample_external_skill(repo, name="bash-helper", description="Needs sandbox", allowed_tools="Bash")
    priv_prop = _propose_sample_external_skill(repo, name="private-helper", description=f"Private {repo}", is_private=True)

    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=True, epic_mod=epic_mod)
    try:
        st_g, body_g = _dispatch(srv_ro, "GET", "/api/governance/state")
        assert st_g == 200
        assert body_g["trusted_catalogs_count"] == 1
        ids = {p["proposal_id"] for p in body_g["external_skill_proposals"]}
        assert pub_prop["proposal_id"] in ids
        assert con_prop["proposal_id"] in ids
        assert priv_prop["proposal_id"] not in ids
        assert str(repo) not in json.dumps(body_g["external_skill_proposals"])

        st_ro_post, _ = _dispatch(
            srv_ro,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": pub_prop["proposal_id"], "decision": "approve_direct", "expected_sha256": pub_prop["bundle_sha256"]},
            headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
        )
        assert st_ro_post == 405
    finally:
        srv_ro.server_close()

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        # Bad CSRF -> 403
        st_csrf, _ = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": pub_prop["proposal_id"], "decision": "approve_direct", "expected_sha256": pub_prop["bundle_sha256"]},
            headers={"X-SwarmCNS-CSRF": "bad"},
        )
        assert st_csrf == 403

        # TOCTOU mismatch -> 409
        st_409, body_409 = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": pub_prop["proposal_id"], "decision": "approve_direct", "expected_sha256": "0" * 64},
            headers=hdrs,
        )
        assert st_409 == 409
        assert body_409["error"] == "toctou_sha256_mismatch"

        # Unknown proposal -> 404
        st_404, _ = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": "EXTPROP-9999", "decision": "reject", "expected_sha256": "0" * 64},
            headers=hdrs,
        )
        assert st_404 == 404

        # Approve direct succeeds for unconstrained skill
        st_ok, body_ok = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": pub_prop["proposal_id"], "decision": "approve_direct", "expected_sha256": pub_prop["bundle_sha256"]},
            headers=hdrs,
        )
        assert st_ok == 200 and body_ok["ok"] is True
        adm = body_ok["decision"]["admitted_skill"]
        assert adm["origin"] == "external_catalog"
        assert adm["admission_mode"] == "direct"
        assert adm["actor_kind"] == "human"
        assert adm["human_approved"] is True

        # Bash-requiring skill denies approve_direct (403) and admits via approve_constrained (200)
        st_dir_blk, _ = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": con_prop["proposal_id"], "decision": "approve_direct", "expected_sha256": con_prop["bundle_sha256"]},
            headers=hdrs,
        )
        assert st_dir_blk == 403

        st_con_ok, body_con = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": con_prop["proposal_id"], "decision": "approve_constrained", "expected_sha256": con_prop["bundle_sha256"]},
            headers=hdrs,
        )
        assert st_con_ok == 200
        assert body_con["decision"]["admitted_skill"]["admission_mode"] == "constrained"

        # Reject private skill proposal
        st_rej, body_rej = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": priv_prop["proposal_id"], "decision": "reject", "expected_sha256": priv_prop["bundle_sha256"]},
            headers=hdrs,
        )
        assert st_rej == 200
        assert body_rej["decision"]["decision"] == "rejected"

        # Re-deciding an already-decided proposal fails closed with HTTP 409 proposal_already_decided
        st_redec, body_redec = _dispatch(
            srv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": priv_prop["proposal_id"], "decision": "approve_direct", "expected_sha256": priv_prop["bundle_sha256"]},
            headers=hdrs,
        )
        assert st_redec == 409
        assert body_redec["error"] == "proposal_already_decided"
    finally:
        srv.server_close()

    # exclude_private=True refuses private external skill proposals with 403 and sanitizes public decision responses
    priv_prop2 = _propose_sample_external_skill(repo, name="private-helper-2", description=f"Secret {repo}", is_private=True)
    pub_prop2 = _propose_sample_external_skill(repo, name="public-helper-2", description=f"Public path {repo}", is_private=False)
    srv_priv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic_mod)
    try:
        hdrs_p = {"X-SwarmCNS-CSRF": srv_priv.cns_csrf_token}
        st_p_deny, body_p_deny = _dispatch(
            srv_priv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": priv_prop2["proposal_id"], "decision": "reject", "expected_sha256": priv_prop2["bundle_sha256"]},
            headers=hdrs_p,
        )
        assert st_p_deny == 403
        assert body_p_deny["error"] == "forbidden_path"

        st_p_ok, body_p_ok = _dispatch(
            srv_priv,
            "POST",
            "/api/governance/external-skills/decide",
            body={"proposal_id": pub_prop2["proposal_id"], "decision": "approve_direct", "expected_sha256": pub_prop2["bundle_sha256"]},
            headers=hdrs_p,
        )
        assert st_p_ok == 200
        assert str(repo) not in json.dumps(body_p_ok["decision"])
    finally:
        srv_priv.server_close()


# ---------------------------------------------------------------------------
# 3. 14-Locale Parity, RTL CSS & Node.js UI Integration Tests
# ---------------------------------------------------------------------------


def test_14_locale_models_and_skills_keys_and_rtl_css() -> None:
    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    new_keys = [
        k for k in en_cat
        if k.startswith((
            "settings.models_",
            "settings.routing_",
            "autopilot.token_advisory_",
            "autopilot.skill_external_badge",
            "autopilot.skill_mode_",
            "gov.token_advisory_",
            "gov.ext_skill_",
        ))
    ]
    assert len(new_keys) == 96

    for code in EXPECTED_LOCALES:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        assert list(cat.keys()) == list(en_cat.keys())
        for k in new_keys:
            assert isinstance(cat[k], str) and cat[k].strip()

    css = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    for marker in (
        ".ltr-iso",
        ".models-mode-bar",
        ".models-profile-row",
        ".models-fb-chip",
        ".ap-token-advisory-banner",
        ".gov-token-advisory-hint",
        ".gov-ext-skill-card",
        '[dir="rtl"] .models-adv-section',
    ):
        assert marker in css


def test_node_frontend_models_routing_test_conn_advisories_and_external_skills_rtl_xss(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, with_trusted_catalog=True)
    xss_prop = _propose_sample_external_skill(
        repo,
        name="xss-skill",
        description='<img src=x onerror="alert(1)"> Untrusted skill body',
        allowed_tools="Bash",
    )
    snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        _, models_payload = _dispatch(srv, "GET", "/api/models/config")
        _, gov_payload = _dispatch(srv, "GET", "/api/governance/state")
        _, ap_payload = _dispatch(srv, "GET", "/api/autopilot/status")
        ap_payload["skills"]["admitted_skills"] = [
            {
                "skill_id": "SKL-0001",
                "name": "external-approved-skill",
                "origin": "external_catalog",
                "admission_mode": "constrained",
                "license_spdx": "MIT",
                "commit_sha": COMMIT_SHA_B,
                "sha256": "c" * 64,
            }
        ]
        ap_payload["skills"]["verified_ids"] = ["SKL-0001"]

        node_script = rf'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const arCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/ar.json", "utf8"));
const bundles = {{ en: enCatalog, ar: arCatalog }};
const snap = {json.dumps(snap)};
const modelsPayload = {json.dumps(models_payload)};
const govPayload = {json.dumps(gov_payload)};
const apPayload = {json.dumps(ap_payload)};
const csrfToken = {json.dumps(srv.cns_csrf_token)};

const byId = new Map();
const makeEl = (tag, props = {{}}) => {{
  let htmlBuf = "";
  const listeners = {{}};
  const el = {{
    tagName: String(tag).toUpperCase(),
    id: props.id || "",
    className: props.className || "",
    hidden: Boolean(props.hidden),
    disabled: Boolean(props.disabled),
    open: false, value: "", checked: false, selected: false, dir: "", textContent: "", title: "", placeholder: "",
    children: [], attrs: {{}}, dataset: props.dataset || {{}}, style: {{}}, scrollTop: 0,
    classList: {{ add(){{}}, remove(){{}}, toggle(){{}}, contains(){{ return false; }} }},
    get innerHTML() {{ return htmlBuf; }},
    set innerHTML(val) {{
      htmlBuf = String(val == null ? "" : val);
      for (const m of htmlBuf.matchAll(/\bid="([^"]+)"/g)) {{
        if (!byId.has(m[1])) makeEl("div", {{ id: m[1] }});
      }}
    }},
    setAttribute(k, v) {{ this.attrs[k] = String(v); if (k === "dir") this.dir = String(v); }},
    getAttribute(k) {{ return k in this.attrs ? this.attrs[k] : null; }},
    appendChild(c) {{ c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; }},
    removeChild(c) {{ this.children = this.children.filter((x) => x !== c); }},
    remove() {{ if (this.id) byId.delete(this.id); }},
    addEventListener(ev, fn) {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    dispatchEvent(ev) {{ for (const fn of (listeners[ev.type] || [])) fn(ev); }},
    click() {{ this.dispatchEvent({{ type: "click" }}); }},
    showModal() {{ this.open = true; }}, close() {{ this.open = false; }}, focus() {{}},
    closest() {{ return null; }}, querySelectorAll() {{ return []; }},
    querySelector(sel) {{
      if (typeof sel === "string" && sel.startsWith("#")) return byId.get(sel.slice(1)) || null;
      if (sel === ".toast-close-btn") return makeEl("button");
      return null;
    }},
    getBoundingClientRect() {{ return {{ left: 0, top: 0, right: 800, bottom: 600 }}; }},
  }};
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
}};

const root = makeEl("html", {{ lang: "en-US", dir: "ltr" }});
const body = makeEl("body");
root.appendChild(body);
for (const id of [
  "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
  "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatSettingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "chatFabWrap", "chatFabBtn", "chatFabHideBtn", "inspectorDialog", "inspectorTitle", "inspectorBadges",
  "inspectorBody", "cmdPalette", "cmdPaletteInput", "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap",
  "exportMenuBtn", "exportDropdown", "toastStack", "topInboxBtn", "topInboxUnreadBadge",
  "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn", "portfolioCountBadge",
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner", "readonlyModeBanner",
  "panel-overview", "panel-kanban", "panel-epics", "panel-graphs", "panel-audit", "panel-chronology", "panel-board"
]) makeEl(id.includes("Dialog") ? "dialog" : "div", {{ id }});

const storageMap = new Map();
const requests = [];
let currentModels = JSON.parse(JSON.stringify(modelsPayload));
let currentGov = JSON.parse(JSON.stringify(govPayload));
let toctouTriggeredOnce = false;

const sandbox = {{
  window: {{
    innerWidth: 1280,
    location: {{ hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" }},
    history: {{ replaceState() {{}} }},
    localStorage: {{
      getItem: (k) => (storageMap.has(k) ? storageMap.get(k) : null),
      setItem: (k, v) => storageMap.set(k, String(v)),
      removeItem: (k) => storageMap.delete(k),
    }},
    matchMedia: () => ({{ matches: false, addEventListener() {{}} }}),
    addEventListener() {{}},
    __EOS_SNAPSHOT__: snap,
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {{
      live_api: "/api/snapshot.json",
      writable: true,
      csrf_token: csrfToken,
      settings_api: "/api/settings",
      models_config_api: "/api/models/config",
      test_connection_api: "/api/settings/test-connection",
      streams_settings_api: "/api/streams/settings",
      governance_state_api: "/api/governance/state",
      external_skills_decide_api: "/api/governance/external-skills/decide",
      autopilot_status_api: "/api/autopilot/status",
    }},
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: enCatalog,
    __EOS_I18N_BUNDLES__: bundles,
  }},
  document: {{
    body, documentElement: root, title: "", hidden: false, activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: () => null, querySelectorAll: () => [], addEventListener() {{}},
  }},
  navigator: {{ languages: ["en-US"] }},
  HTMLDialogElement: function() {{}},
  AbortController, ResizeObserver: class {{ observe(){{}} disconnect(){{}} }},
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {{}}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {{}},
  console,
  fetch: async (url, init = {{}}) => {{
    const method = (init && init.method) || "GET";
    const hdrs = (init && init.headers) || {{}};
    const bodyObj = init && init.body ? JSON.parse(init.body) : null;
    requests.push({{ method, url, hdrs, bodyObj }});
    if (url === "/api/settings") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ provider: "local", model: "eos-local", providers: currentModels.providers, requires_key: false }}) }};
    }}
    if (url === "/api/models/config" && method === "GET") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => currentModels }};
    }}
    if (url === "/api/models/config" && method === "POST") {{
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfToken);
      if (bodyObj.preset === "local_first_3_tier") {{
        currentModels.active_preset = "local_first_3_tier";
        currentModels.profiles.local_ollama = {{ name: "local_ollama", provider: "ollama", model: "qwen2.5:14b", base_url: "http://127.0.0.1:11434/v1", api_key_env: "", cost_tier: "zero", allow_card_override: true, enabled: true, model_family: "open_weights", circuit_closed: true }};
        currentModels.profiles.low_tier = {{ name: "low_tier", provider: "openrouter", model: "openai/gpt-4.1-mini", base_url: "https://openrouter.ai/api/v1", api_key_env: "OPENROUTER_API_KEY", cost_tier: "low", allow_card_override: true, enabled: true, model_family: "openai", circuit_closed: true }};
        currentModels.surfaces.dashboard_chat = {{ profile: "low_tier", fallbacks: ["local_ollama", "local_default"] }};
        currentModels.surfaces.cross_model_verifier = {{ profile: "local_default", fallbacks: [] }};
      }} else {{
        currentModels.active_preset = bodyObj.active_preset || "custom";
        currentModels.allow_fallback_cost_escalation = Boolean(bodyObj.allow_fallback_cost_escalation);
        if (bodyObj.surfaces) currentModels.surfaces = bodyObj.surfaces;
        if (bodyObj.caps) currentModels.caps = bodyObj.caps;
      }}
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => currentModels }};
    }}
    if (url === "/api/settings/test-connection" && method === "POST") {{
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfToken);
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ ok: true, provider: "local", model: "eos-local", status: "ok", latency_ms: 4 }}) }};
    }}
    if (url === "/api/streams/settings") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ ok: true, streams: [] }}) }};
    }}
    if (url === "/api/governance/state") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => currentGov }};
    }}
    if (url === "/api/governance/external-skills/decide" && method === "POST") {{
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfToken);
      if (!toctouTriggeredOnce) {{
        toctouTriggeredOnce = true;
        return {{ ok: false, status: 409, headers: {{ get: () => null }}, json: async () => ({{ ok: false, error: "toctou_sha256_mismatch", message: "SHA changed" }}) }};
      }}
      currentGov.external_skill_proposals[0].status = "approved_constrained";
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ ok: true, state: currentGov }}) }};
    }}
    if (url === "/api/autopilot/status") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => apPayload }};
    }}
    throw new Error("Unexpected fetch: " + method + " " + url);
  }},
  module: {{ exports: {{}} }},
}};
sandbox.HTMLDialogElement.prototype = {{ closedBy: "any" }};
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

const walkAll = (n, out = []) => {{ out.push(n); (n.children || []).forEach((c) => walkAll(c, out)); return out; }};

(async () => {{
  await app.__EOS_I18N_API__.setLocale("ar");
  assert.strictEqual(root.dir, "rtl");

  // 1. #chatSettingsBtn opens #settingsModelsPanel directly with #eosSettingsForm + Test Connection + caps
  byId.get("chatSettingsBtn").click();
  await new Promise((r) => setTimeout(r, 20));
  assert.strictEqual(byId.get("settingsModelsPanel").hidden, false);
  assert(byId.get("eosSettingsForm"), "#eosSettingsForm preserved");
  assert(byId.get("simpleTestConnectionBtn"), "Simple Test Connection button present");
  assert(byId.get("settingsSimpleDailyCapUsd"), "Simple daily USD cap present");
  assert(byId.get("settingsSimplePerCardCapUsd"), "Simple per-card USD cap present");
  assert(byId.get("settingsModelsZeroTip"), "$0 Local tip present");

  await app.testModelConnectionRequest({{ profile_config: {{ provider: "local" }} }}, byId.get("simpleTestConnectionResult"));
  assert(requests.some((r) => r.url === "/api/settings/test-connection"));

  // 2. Switch to Advanced mode: presets, named profiles, 7 task surfaces, fallback chips, Cross-Model Guard shield
  byId.get("settingsModelsModeAdvancedBtn").click();
  assert.strictEqual(byId.get("settingsModelsSimplePane").hidden, true);
  assert.strictEqual(byId.get("settingsModelsAdvancedPane").hidden, false);
  assert(byId.get("modelsPresetLocalOnlyBtn"), "$0 Local-Only preset btn");
  assert(byId.get("modelsPreset3TierBtn"), "Local-First 3-Tier preset btn");
  assert(byId.get("modelsCrossModelGuardBadge"), "Cross-Model Guard Active shield rendered");

  // Apply 1-click Local-First 3-Tier preset
  byId.get("modelsPreset3TierBtn").click();
  await new Promise((r) => setTimeout(r, 20));
  assert(requests.some((r) => r.url === "/api/models/config" && r.bodyObj && r.bodyObj.preset === "local_first_3_tier"));

  const advNodes = walkAll(byId.get("settingsModelsAdvancedPane"));
  const surfaceRows = advNodes.filter((n) => n.dataset && n.dataset.taskSurface);
  assert.strictEqual(surfaceRows.length, 7, "All 7 active task surfaces rendered");

  // Move fallback down on dashboard_chat
  const moveDownBtn = advNodes.find((n) => n.dataset && n.dataset.fbMove === "down" && n.dataset.fbSurface === "dashboard_chat");
  assert(moveDownBtn, "Fallback reorder button rendered");
  moveDownBtn.click();

  // Verify anti-escalation warning badge when zero-tier surface has paid fallback
  app.state.modelsConfigDraft.allow_fallback_cost_escalation = false;
  app.state.modelsConfigDraft.surfaces.inbox_triage = {{ profile: "local_default", fallbacks: ["low_tier"] }};
  app.renderModelsAdvancedSection(byId.get("settingsModelsAdvancedPane"));
  const escNodes = walkAll(byId.get("settingsModelsAdvancedPane"));
  assert(escNodes.some((n) => n.dataset && n.dataset.antiEscalationWarn === "inbox_triage"), "Anti-escalation warning badge rendered");

  // Save advanced routing
  byId.get("modelsSaveAdvancedBtn").click();
  await new Promise((r) => setTimeout(r, 20));
  assert(requests.some((r) => r.url === "/api/models/config" && r.method === "POST" && r.bodyObj && r.bodyObj.surfaces));

  // Verify LTR isolation on env input & daily cap
  assert.strictEqual(byId.get("modelsAdvDailyCapUsd").getAttribute("dir"), "ltr");
  const envInput = escNodes.find((n) => n.dataset && n.dataset.profileEnvKey === "low_tier");
  assert(envInput && envInput.getAttribute("dir") === "ltr", "Env key input must be LTR-isolated");

  // 3. Autopilot IDE-31 Advisory + dismiss + External Admitted Skill badges
  const apHtml = app.renderAutopilotModuleBody(apPayload);
  assert(apHtml.includes("apTokenAdvisoryBanner"), "IDE-31 advisory banner rendered in Autopilot");
  assert(apHtml.includes(arCatalog["autopilot.skill_external_badge"]), "External badge rendered in Admitted Skills");
  assert(apHtml.includes(arCatalog["autopilot.skill_mode_constrained"]), "Constrained mode pill rendered");
  assert(apHtml.includes("MIT"), "License pill rendered");
  assert(apHtml.includes('dir="ltr"'), "LTR isolation present on SHA/license");
  const apHost = makeEl("div");
  apHost.innerHTML = apHtml;
  app.bindAutopilotModuleEvents(apHost);
  byId.get("apDismissTokenAdvisoryBtn").click();
  assert.strictEqual(app.state.tokenAdvisoryDismissed, true);
  assert(!app.renderAutopilotModuleBody(apPayload).includes("apTokenAdvisoryBanner"), "Dismissed advisory stays hidden");

  // 4. Policy Studio 1-line daily cap hint + Zero-Tax External Skill Proposals + XSS escaping + TOCTOU 409
  app.state.governanceData = {{ trusted_catalogs_count: 0, external_skill_proposals: [], proposals: [], decisions: [] }};
  const zeroTaxHtml = app.renderGovernanceStudioHtml();
  assert(!zeroTaxHtml.includes("govExtSkillsPanel"), "External skill panel hidden when trusted_catalogs_count==0 and no proposals");
  assert(zeroTaxHtml.includes("govTokenCapHint"), "Policy Studio 1-line daily-cap hint rendered");

  app.state.governanceData = currentGov;
  const extHtml = app.renderExternalSkillProposalsHtml(currentGov, true);
  assert(extHtml.includes("govExtSkillsPanel"), "External skill panel rendered when proposals exist");
  assert(!extHtml.includes("<img src=x"), "XSS payload must be escaped");
  assert(extHtml.includes("&lt;img src=x"), "Escaped XSS payload present");
  assert(extHtml.includes({json.dumps(COMMIT_SHA_A)}), "Full 40-char commit SHA rendered");
  assert(extHtml.includes('data-ext-skill-decide="approve_direct"'), "Approve Direct button rendered");
  assert(extHtml.includes('data-ext-skill-decide="approve_constrained"'), "Approve Constrained button rendered");
  assert(extHtml.includes('data-ext-skill-decide="reject"'), "Reject button rendered");

  // Governance attention count folds pending external skill proposals
  const attn = app.getEffectiveHumanAttentionState();
  assert.strictEqual(attn.pendingExternalSkillProposals, 1);

  // TOCTOU 409 then 200 decide flow
  await app.decideExternalSkillProposalRequest({json.dumps(xss_prop["proposal_id"])}, "approve_constrained", {json.dumps(xss_prop["bundle_sha256"])});
  await app.decideExternalSkillProposalRequest({json.dumps(xss_prop["proposal_id"])}, "approve_constrained", {json.dumps(xss_prop["bundle_sha256"])});
  assert.strictEqual(currentGov.external_skill_proposals[0].status, "approved_constrained");

  console.log("NODE_MODELS_AND_EXTERNAL_SKILLS_UI_OK");
}})();
'''
        out = _run_node(node_script)
        assert "NODE_MODELS_AND_EXTERNAL_SKILLS_UI_OK" in out
    finally:
        srv.server_close()
