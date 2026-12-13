"""Comprehensive regression & seam tests for EOS v1.9.3 Privacy-Seam Fixes (S1-02)."""

from __future__ import annotations

import io
import json
import os
import site
import sqlite3
import subprocess
import sys
import warnings
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_backlog  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_init  # noqa: E402
import cns_mandates  # noqa: E402
import cns_mcp  # noqa: E402
import cns_privacy  # noqa: E402
import cns_recall  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402
from modules.ops import ops as ops_mod  # noqa: E402
from modules.trackers import bridge as trk_bridge  # noqa: E402
from modules.trackers import observability as trk_obs  # noqa: E402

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
    cns_config.clear_module_hook_cache()
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    cns_mandates._GOV_CACHE.clear()
    return fake_home


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _init_git_repo(
    tmp_path: Path,
    name: str = "seam_repo",
    *,
    remote_url: str | None = None,
    posture: str | None = None,
    modules: tuple[str, ...] = (),
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    if remote_url:
        _git(repo, "remote", "add", "origin", remote_url)
    install_mod.install(repo, with_starter=True)
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_doc = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_doc["repo_id"] = name
    if modules:
        cfg_doc["modules"] = list(modules)
    if posture:
        cfg_doc["privacy"] = {"repo_posture": posture}
    cfg_path.write_text(yaml.safe_dump(cfg_doc, sort_keys=False), encoding="utf-8")
    (repo / ".gitignore").write_text(
        "\n".join([*cns_init.REQUIRED_GITIGNORE_ENTRIES, ".eos-local/", ".eos-board/", "private-epics/", "internal/private/"]) + "\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    return repo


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


def _call_mcp_tool(server: cns_mcp.EosMcpServer, name: str, args: dict[str, Any] | None = None) -> tuple[bool, dict[str, Any]]:
    resp = server.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args or {}}}
    )
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res.get("isError")), payload


# ---------------------------------------------------------------------------
# 1. Seam #3: cns_site & streams (fail-closed card check, meta.repo_posture,
#    repo_private export-public strip, build_site warning, Dashboard APIs)
# ---------------------------------------------------------------------------


def test_is_private_visibility_card_file_fails_closed_and_handles_tiers(tmp_path: Path) -> None:
    unclosed = tmp_path / "unclosed.md"
    unclosed.write_text("---\nid: S1-01\nvisibility: public\n", encoding="utf-8")
    assert cns_site._is_private_visibility_card_file(unclosed) is True

    bad_yaml = tmp_path / "bad_yaml.md"
    bad_yaml.write_text("---\n: [broken\n---\n", encoding="utf-8")
    assert cns_site._is_private_visibility_card_file(bad_yaml) is True

    bad_vis = tmp_path / "bad_vis.md"
    bad_vis.write_text("---\nvisibility: unknown_tier\n---\n", encoding="utf-8")
    assert cns_site._is_private_visibility_card_file(bad_vis) is True

    local_priv = tmp_path / "local_priv.md"
    local_priv.write_text("---\nvisibility: local_private\n---\n", encoding="utf-8")
    assert cns_site._is_private_visibility_card_file(local_priv) is True

    repo_priv = tmp_path / "repo_priv.md"
    repo_priv.write_text("---\nvisibility: repo_private\n---\n", encoding="utf-8")
    assert cns_site._is_private_visibility_card_file(repo_priv, include_repo_private=False) is False
    assert cns_site._is_private_visibility_card_file(repo_priv, include_repo_private=True) is True

    sym = tmp_path / "sym.md"
    sym.symlink_to(tmp_path / "missing_target.md")
    assert cns_site._is_private_visibility_card_file(sym) is True

    pub = tmp_path / "pub.md"
    pub.write_text("---\nvisibility: public\n---\n", encoding="utf-8")
    assert cns_site._is_private_visibility_card_file(pub, include_repo_private=True) is False


def test_streams_meta_posture_and_export_public_strips_repo_private_and_build_site_warns(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "pub_export_repo", remote_url="https://github.com/org/repo.git", posture="private_team")
    cns_privacy.pin_repo_privacy_posture(repo, "private_team", by="human", update_config=False)

    pub_ep_dir = repo / "specs" / "EPIC_010_PUB"
    epic_mod.init_epic(pub_ep_dir, "EPIC_010_PUB", "Public Epic", light=True)
    pub_ep = epic_mod.load_epic(pub_ep_dir)
    epic_mod.new_card(pub_ep, "S1-01", "Public Card Visible", "S1", visibility="public")
    epic_mod.new_card(pub_ep, "S1-02", "Team Confidential Card Secret", "S1", visibility="repo_private")

    team_stream_dir = repo / "team_ops" / "EPIC_011_TEA"
    epic_mod.init_epic(team_stream_dir, "EPIC_011_TEA", "Team Stream Epic", light=True)
    team_ep = epic_mod.load_epic(team_stream_dir)
    epic_mod.new_card(team_ep, "S1-01", "Team Stream Secret Card", "S1")

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg["streams"] = [
        {"id": "specs", "title": "Specs", "path": "specs", "kind": "epics_dir", "visibility": "public"},
        {"id": "team_ops", "title": "Team Ops", "path": "team_ops", "kind": "epics_dir", "visibility": "repo_private"},
    ]
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    cns_privacy.pin_repo_privacy_posture(repo, "private_team", by="human", update_config=False)

    snap = streams.collect_repo_snapshot(repo, exclude_private=False, epic_mod=epic_mod, lite=True)
    assert snap["meta"]["repo_posture"] == "private_team"
    assert snap["meta"]["privacy_pin_valid"] is True
    assert "private_team" in snap["meta"]["privacy_banner"]
    assert snap["meta"]["private"] is True

    # evaluate_public_export_filter unconditionally strips repo_private, tracked, local_private
    for vis in ("repo_private", "tracked", "local_private", "private", "ops"):
        assert cns_site.evaluate_public_export_filter(vis, "public_summary", "core", "public") == "strip"

    # export_public_progress excludes repo_private streams, epics, and cards
    pub_out = tmp_path / "public_export"
    exp_res = cns_site.export_public_progress(repo, pub_out, epic_mod=epic_mod)
    serialized_pub = json.dumps(exp_res["payload"])
    assert "Public Card Visible" in serialized_pub
    assert "Team Confidential Card Secret" not in serialized_pub
    assert "Team Stream Secret Card" not in serialized_pub
    assert "EPIC_011_TEA" not in serialized_pub

    # build_site(exclude_private=False) emits a warning when repo_private/private data is present
    static_out = tmp_path / "static_site"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        built = cns_site.build_site(repo, static_out, exclude_private=False, epic_mod=epic_mod)
    assert built["warnings"]
    assert any("exclude_private=False" in str(w.message) for w in caught)

    # Public hygiene scanner consumes cns_secret_patterns (sk-proj-* & sntrys_*)
    syn_proj = "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"
    assert cns_site.check_public_secret_hygiene({"note": syn_proj})
    syn_sntry = "sntrys_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"
    assert cns_site.check_public_secret_hygiene({"note": syn_sntry})


def test_dashboard_privacy_http_apis_and_security_guards(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "dash_priv_repo", remote_url="https://github.com/org/repo.git")
    ep_dir = repo / "specs" / "EPIC_001_PRV"
    epic_mod.init_epic(ep_dir, "EPIC_001_PRV", "Main", light=True)
    ep = epic_mod.load_epic(ep_dir)
    c_path = epic_mod.new_card(ep, "S1-01", "Tracked Card", "S1")
    rel_card = c_path.relative_to(repo).as_posix()

    secret_card = repo / "specs" / "EPIC_001_PRV" / "_cns" / "work" / "S1-02.md"
    secret_card.write_text(
        "---\nid: S1-02\ntitle: Leak\nstage: S1\nstatus: todo\n---\n\nkey=" + "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12\n",
        encoding="utf-8",
    )

    ro_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic_mod)
    wr_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": wr_srv.cns_csrf_token}

        # GET /api/privacy/posture
        st, posture_get = _dispatch_site(wr_srv, "GET", "/api/privacy/posture")
        assert st == 200
        assert posture_get["ok"] is True
        assert posture_get["repo_posture"] == "private_may_publish"
        assert posture_get["has_remote"] is True
        assert set(posture_get["valid_postures"]) == set(cns_privacy.VALID_REPO_POSTURES)

        # Read-only & CSRF & Host guards on POST routes
        for route, body in (
            ("/api/privacy/posture", {"repo_posture": "private_team"}),
            ("/api/privacy/exception", {"rel_path": rel_card, "rule_code": "PRIV-02", "reason": "ok"}),
            ("/api/privacy/exception-revoke", {"exception_id": "exc_missing"}),
        ):
            st_ro, _ = _dispatch_site(ro_srv, "POST", route, body_json=body, headers={"X-SwarmCNS-CSRF": ro_srv.cns_csrf_token})
            assert st_ro == 405
            st_csrf, _ = _dispatch_site(wr_srv, "POST", route, body_json=body, headers={"X-SwarmCNS-CSRF": "bad-token"})
            assert st_csrf == 403
            st_host, _ = _dispatch_site(wr_srv, "POST", route, body_json=body, headers=hdrs, host_header="evil.example:8765")
            assert st_host == 403

        # POST /api/privacy/posture pins & updates config
        st_pin, pin_resp = _dispatch_site(
            wr_srv, "POST", "/api/privacy/posture", body_json={"repo_posture": "private_team"}, headers=hdrs
        )
        assert st_pin == 200
        assert pin_resp["repo_posture"] == "private_team"
        assert pin_resp["pin"]["pinned"] is True
        assert pin_resp["pin"]["valid"] is True

        # Layer-0 rule or file containing raw credential MUST be rejected with HTTP 400
        st_l0, l0_resp = _dispatch_site(
            wr_srv,
            "POST",
            "/api/privacy/exception",
            body_json={"rel_path": rel_card, "rule_code": "hard_never_commit", "reason": "try bypass"},
            headers=hdrs,
        )
        assert st_l0 == 400
        assert l0_resp["error"] == "deny_hard_never_commit"

        st_sec, sec_resp = _dispatch_site(
            wr_srv,
            "POST",
            "/api/privacy/exception",
            body_json={"rel_path": "specs/EPIC_001_PRV/_cns/work/S1-02.md", "rule_code": "PRIV-02", "reason": "bad"},
            headers=hdrs,
        )
        assert st_sec == 400
        assert sec_resp["error"] == "deny_hard_never_commit"

        # Valid PRIV-02 exception succeeds & revokes cleanly
        st_ex, ex_resp = _dispatch_site(
            wr_srv,
            "POST",
            "/api/privacy/exception",
            body_json={"rel_path": rel_card, "rule_code": "PRIV-02", "reason": "Approved doc summary"},
            headers=hdrs,
        )
        assert st_ex == 200
        exc_id = ex_resp["exception"]["id"]
        assert ex_resp["exception"]["caller_surface"] == "dashboard_human"

        _, posture_after = _dispatch_site(wr_srv, "GET", "/api/privacy/posture")
        assert any(e["id"] == exc_id for e in posture_after["exceptions"])

        st_rev, rev_resp = _dispatch_site(
            wr_srv, "POST", "/api/privacy/exception-revoke", body_json={"exception_id": exc_id}, headers=hdrs
        )
        assert st_rev == 200
        assert rev_resp["revoked"] is True

        _, posture_revoked = _dispatch_site(wr_srv, "GET", "/api/privacy/posture")
        assert all(e["id"] != exc_id for e in posture_revoked["exceptions"])
    finally:
        ro_srv.server_close()
        wr_srv.server_close()


# ---------------------------------------------------------------------------
# 2. Seam #5: cns_mcp.py (decision visibility, source_visibility enum,
#    HTTP exclude_private default, HUMAN_ONLY_ESCAPE_TOOLS)
# ---------------------------------------------------------------------------


def test_mcp_decision_visibility_http_defaults_schema_and_escape_wall(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "mcp_seam_repo")
    pub_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public Epic", light=True)
    pub_ep = epic_mod.load_epic(pub_dir)
    epic_mod.new_card(pub_ep, "S1-01", "Public Ready Item", "S1")
    (pub_ep.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n"
        "## D-20261210-01 — Public Architecture Choice\n"
        "- **Date/Time (ET):** 2026-12-10 10:00\n"
        "- **By:** owner\n"
        "- **Status:** active\n"
        "- **Visibility:** public\n"
        "- **Decision:** Keep public schema clean.\n\n"
        "## D-20261210-02 — Private Margin Pricing\n"
        "- **Date/Time (ET):** 2026-12-10 10:05\n"
        "- **By:** owner\n"
        "- **Status:** active\n"
        "- **Visibility:** repo_private\n"
        "- **Decision:** Secret internal discount 42%.\n\n"
        "## D-20261210-03 — Local Private Founder Note\n"
        "- **Date/Time (ET):** 2026-12-10 10:10\n"
        "- **By:** owner\n"
        "- **Status:** active\n"
        "- **Visibility:** local_private\n"
        "- **Decision:** Secret medical HR item.\n",
        encoding="utf-8",
    )

    priv_dir = repo / ".eos-local" / "streams" / "EPIC_999_PRV"
    epic_mod.init_epic(priv_dir, "EPIC_999_PRV", "Private Epic", light=True)
    priv_ep = epic_mod.load_epic(priv_dir)
    epic_mod.new_card(priv_ep, "S1-99", "Secret Private Stream Card", "S1")

    # 1. Per-decision visibility honored in cns://decisions when exclude_private=True
    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")
    decs_res = cns_mcp._read_resource_decisions(ro_srv, exclude_private_requested=True)
    dec_ids = {d["id"] for d in decs_res["decisions"]}
    assert "D-20261210-01" in dec_ids
    assert "D-20261210-02" not in dec_ids
    assert "D-20261210-03" not in dec_ids
    assert "Secret internal discount" not in json.dumps(decs_res)
    assert "Secret medical HR" not in json.dumps(decs_res)

    # 2. HTTP transport enforces fail-closed exclude_private=True default when omitted,
    # while solo owner_readonly explicit exclude_private=False remains permitted
    http_oro = cns_mcp.EosMcpServer(repo, profile="owner_readonly")
    http_oro.cns_mcp_http_profile = "owner_readonly"  # type: ignore[attr-defined]
    is_err, ready_default = _call_mcp_tool(http_oro, "cns_ready", {})
    assert not is_err
    assert "Secret Private Stream Card" not in json.dumps(ready_default)

    is_err2, ready_explicit = _call_mcp_tool(http_oro, "cns_ready", {"exclude_private": False})
    assert not is_err2
    assert "Secret Private Stream Card" in json.dumps(ready_explicit)

    is_err3, rec_default = _call_mcp_tool(http_oro, "cns_recall_related", {"query": "Secret"})
    assert not is_err3
    assert rec_default["exclude_private"] is True

    # 3. source_visibility enum includes private_email & internal_private
    kf_schema = cns_mcp.TOOL_REGISTRY["cns_knowledge_flag"].input_schema
    src_enum = kf_schema["properties"]["source_visibility"]["enum"]
    assert "private_email" in src_enum
    assert "internal_private" in src_enum

    # 4. Privacy relaxation / exception / history rewrite actions remain human-only escapes
    for esc in ("cns_privacy_exception_grant", "cns_privacy_relax", "cns_privacy_pin", "cns_git_history_rewrite"):
        assert esc in cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS
        err_flag, err_payload = _call_mcp_tool(cns_mcp.EosMcpServer(repo, profile="full"), esc, {})
        assert err_flag is True
        assert err_payload["error_type"] == "HumanOnlyEscapeDenied"


# ---------------------------------------------------------------------------
# 3. Seam #6: cns_backlog.py & cns_recall.py (PRIV-06 one-way references)
# ---------------------------------------------------------------------------


def test_backlog_promote_public_to_private_enforces_priv06_and_recall_strips_companions(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "priv06_repo")
    pub_dir = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_dir, "EPIC_001_PUB", "Public Backlog", light=True)
    pub_ep = epic_mod.load_epic(pub_dir)
    src_path = epic_mod.new_card(pub_ep, "IDE-01", "Confidential Partner Evaluation", "IDE", status="deferred", scope="Public stub.")

    priv_dir = repo / ".eos-local" / "streams" / "EPIC_900_PRV"
    epic_mod.init_epic(priv_dir, "EPIC_900_PRV", "Confidential Stream", light=True)

    res = cns_backlog.promote_card(
        repo,
        src_card_id="IDE-01",
        from_epic="EPIC_001_PUB",
        to_epic=str(priv_dir),
        stage="S1",
        epic_mod=epic_mod,
    )
    assert res["moved_to"] is None
    assert res["has_private_companion"] is True
    assert res["public_ref"] == "EPIC_001_PUB/IDE-01"

    # Public source card MUST NOT contain private epic ID, private card path, or moved_to
    pub_text = src_path.read_text(encoding="utf-8")
    assert "EPIC_900_PRV" not in pub_text
    assert ".eos-local" not in pub_text
    assert "moved_to:" not in pub_text
    assert "has_private_companion: true" in pub_text

    # Private destination card holds one-way Private -> Public public_ref
    dest_card = epic_mod.parse_card(repo / res["dest_path"])
    assert dest_card.opt("public_ref") == "EPIC_001_PUB/IDE-01"
    assert dest_card.opt("promoted_from") == "EPIC_001_PUB/IDE-01"

    # Backlog reconciliation passes cleanly on PRIV-06 split
    rec_rep = cns_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
    assert rec_rep["ok"] is True, rec_rep

    # Also create a repo_private card in public epic and verify recall excludes it from fts_public
    repo_priv_card = epic_mod.new_card(
        pub_ep,
        "S1-02",
        "Repo Private Strategy Card",
        "S1",
        visibility="repo_private",
        scope="Quarterly margin target 88%.",
    )
    assert repo_priv_card.is_file()

    idx_info = cns_recall.build_or_refresh_recall_index(repo, force=True)
    db_path = Path(idx_info["db_path"])
    with sqlite3.connect(str(db_path)) as conn:
        fts_pub_rows = conn.execute("SELECT doc_id, title, body, tokens_meta FROM fts_public").fetchall()
        pub_blob = json.dumps(fts_pub_rows)
        assert "EPIC_900_PRV" not in pub_blob
        assert "Repo Private Strategy Card" not in pub_blob
        assert "Quarterly margin target" not in pub_blob
        assert "public_ref" not in pub_blob

    recall_pub = cns_recall.query_recall(repo, "margin", exclude_private=True)
    assert recall_pub["anchors"] == []
    recall_split = cns_recall.query_recall(repo, "EPIC_900_PRV", exclude_private=True)
    assert recall_split["anchors"] == []
    # Querying the public stub card must never traverse public_ref backward into EPIC_900_PRV
    recall_stub = cns_recall.query_recall(repo, "Confidential Partner Evaluation", exclude_private=True)
    assert "EPIC_900_PRV" not in json.dumps(recall_stub)

    # Promoting a public card with a private depends_on/spec pointer into another public epic fails closed (PRIV-06)
    pub_dest_dir = repo / "specs" / "EPIC_002_PUB"
    epic_mod.init_epic(pub_dest_dir, "EPIC_002_PUB", "Second Public Epic", light=True)
    epic_mod.new_card(
        pub_ep,
        "IDE-02",
        "Bad Cross Pointer",
        "IDE",
        status="deferred",
        depends_on=["EPIC_900_PRV/S1-01"],
    )
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_info:
        cns_backlog.promote_card(
            repo,
            src_card_id="IDE-02",
            from_epic="EPIC_001_PUB",
            to_epic="EPIC_002_PUB",
            stage="S1",
            epic_mod=epic_mod,
        )
    assert exc_info.value.decision == "PRIV-06"


# ---------------------------------------------------------------------------
# 4. Seam #7: trackers/bridge.py & trackers/observability.py
# ---------------------------------------------------------------------------


def test_trackers_split_secret_vs_pii_blocks_raw_secret_even_with_allow_pii_private(tmp_path: Path) -> None:
    # Backwards-compatible 6-arg gate still works; 7th arg has_secret=True denies raw secrets even in private stream
    assert trk_bridge.evaluate_tracker_import_gate(True, False, True, True, True, False) == "allow_quarantined"
    assert trk_bridge.evaluate_tracker_import_gate(True, False, True, True, True, False, has_secret=True) == "deny_raw_secret"

    repo = _init_git_repo(tmp_path, "trk_seam_repo")
    priv_ep = repo / "internal" / "founder-private" / "EPIC_002_CRM"
    (repo / ".gitignore").write_text("internal/founder-private/\n.eos-local/\n", encoding="utf-8")
    epic_mod.init_epic(priv_ep, "EPIC_002_CRM", "Private CRM", light=True)

    # PII-only record succeeds in private gitignored stream with --allow-pii-private
    ok_res = trk_bridge.sync_import(
        priv_ep,
        "salesforce",
        [{"Id": "00Q100", "Name": "VIP Contact", "Email": "vip@partner.example", "StageName": "Lead"}],
        allow_pii_private=True,
    )
    assert ok_res["created_count"] == 1

    # Raw secret record MUST be denied even in private gitignored stream with --allow-pii-private
    syn_proj = "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"
    plan_sec = trk_bridge.sync_plan(
        priv_ep,
        "linear",
        [{"id": "LIN-9", "identifier": "LIN-9", "title": "Token leak", "description": f"tok={syn_proj}", "state": {"name": "Todo"}}],
        allow_pii_private=True,
    )
    assert plan_sec["gate_verdict"] == "deny_raw_secret"
    assert plan_sec["summary"]["blocked_pii"] == 1

    with pytest.raises(epic_mod.CnsError, match="deny_raw_secret"):
        trk_bridge.sync_import(
            priv_ep,
            "linear",
            [{"id": "LIN-9", "identifier": "LIN-9", "title": "Token leak", "description": f"tok={syn_proj}", "state": {"name": "Todo"}}],
            allow_pii_private=True,
        )

    # Observability scrubber strips canonical secrets even when scrub_pii=False
    scrubbed = trk_obs.scrub_observability_text(f"err token={syn_proj} email=dev@example.com", scrub_pii=False)
    assert syn_proj not in scrubbed
    assert "dev@example.com" in scrubbed


# ---------------------------------------------------------------------------
# 5. Seam #1: modules/ops/ops.py posture-aware pii_scan & validate
# ---------------------------------------------------------------------------


def test_ops_posture_parameterized_repo_private_crm_and_always_block_secrets(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "ops_posture_repo", remote_url="https://github.com/org/ops.git", posture="private_team", modules=("ops",))
    cns_privacy.pin_repo_privacy_posture(repo, "private_team", by="human", update_config=False)

    ep_dir = repo / "specs" / "EPIC_001_CRM"
    epic_mod.init_epic(ep_dir, "EPIC_001_CRM", "Team CRM", light=True)
    ep = epic_mod.load_epic(ep_dir)
    c1 = epic_mod.new_card(
        ep,
        "CRM-01",
        "Enterprise Customer",
        "CRM",
        visibility="repo_private",
        scope="Contact: buyer@enterprise.example",
    )
    _git(repo, "add", str(c1))
    _git(repo, "commit", "-m", "add repo_private crm card")

    # 1. In pinned private_team posture, repo_private CRM card with business email passes cleanly
    scan_team = ops_mod.pii_scan(repo, strict=True)
    assert scan_team["ok"] is True, scan_team
    cards, _ = epic_mod.load_cards(ep)
    rep_team = epic_mod.Report()
    ops_mod.validate(ep, cards, rep_team)
    assert rep_team.errors == []

    # 2. Raw secret in repo_private CRM card is STILL hard-blocked in private_team
    syn_ant = "sk-ant-api03-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12"
    c2 = epic_mod.new_card(
        ep,
        "CRM-02",
        "Leaked Key CRM",
        "CRM",
        visibility="repo_private",
        scope=f"token={syn_ant}",
    )
    _git(repo, "add", str(c2))
    _git(repo, "commit", "-m", "add crm card with raw secret")
    scan_sec = ops_mod.pii_scan(repo, strict=True)
    assert scan_sec["ok"] is False
    assert any(v["id"] == "CRM-02" and "raw_credential" in v["kinds"] for v in scan_sec["violations"])
    cards2, _ = epic_mod.load_cards(ep)
    rep_sec = epic_mod.Report()
    ops_mod.validate(ep, cards2, rep_sec)
    assert any("CRM-02" in e and "hard_never_commit" in e for e in rep_sec.errors)

    # 3. Switching posture to public blocks repo_private CRM-01 PII cleanly
    c2.unlink()
    _git(repo, "rm", "-q", str(c2))
    _git(repo, "commit", "-m", "remove CRM-02")
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human", update_config=True)
    scan_pub = ops_mod.pii_scan(repo, strict=True)
    assert scan_pub["ok"] is False
    assert any(v["id"] == "CRM-01" for v in scan_pub["violations"])


# ---------------------------------------------------------------------------
# 6. Seam #8: cns_doctor.py PRIV-05 dedup, local_only+remote warning, pin tamper, runtime health
# ---------------------------------------------------------------------------


def test_doctor_priv05_dedup_local_only_remote_warning_pin_tamper_and_runtime_health(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "doc_seam_repo", posture="local_only")
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Test", light=True)
    ep = epic_mod.load_epic(ep_dir)
    leak_card = epic_mod.new_card(
        ep,
        "S1-01",
        "Email Leak Card",
        "S1",
        extra_meta={"sender_email": "alice@private.example", "source_visibility": "private_email"},
    )
    _git(repo, "add", str(leak_card))
    _git(repo, "commit", "-m", "tracked sender_email leak")

    # Add remote later while posture remains local_only
    _git(repo, "remote", "add", "origin", "https://github.com/org/later-remote.git")

    # Pin private_team first, then tamper config back to local_only without re-pinning
    cns_privacy.pin_repo_privacy_posture(repo, "private_team", by="human", update_config=False)

    rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)

    # PRIV-05 must appear ONLY under DOC-19, never duplicated under DOC-11
    priv05_doc19 = [
        f for f in rep["findings"]
        if f["code"] == "DOC-19" and f.get("category") == "private_department_leak" and "S1-01" in f["path"]
    ]
    priv05_doc11 = [
        f for f in rep["findings"]
        if f["code"] == "DOC-11" and (f.get("details") or {}).get("code") == "PRIV-05"
    ]
    assert len(priv05_doc19) == 1
    assert priv05_doc11 == []

    # local_only + remote warning emitted under DOC-11
    assert any(
        f["code"] == "DOC-11" and f["category"] == "privacy_posture_remote_mismatch" and f["severity"] == "warning"
        for f in rep["findings"]
    )

    # Pin tamper check surfaces error under DOC-11
    assert any(
        f["code"] == "DOC-11" and (f.get("details") or {}).get("decision") == "deny_policy_pin_tampered"
        for f in rep["findings"]
    )

    # Runtime health populated cleanly without breaking strict mode
    assert rep["runtime_health"]["python_version"]
    assert rep["runtime_health"]["yaml_backend"] in ("pyyaml", "stdlib_fallback")


def test_privacy_posture_api_exclude_private_redacts_banner_and_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Delta Verifier P2 regression: GET /api/privacy/posture under exclude_private=True never leaks local-private paths or exception counts."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("CNS_HOME", str(home))
    repo = tmp_path / "pub_banner_repo"
    (repo / "eos").mkdir(parents=True)
    (repo / "docs").mkdir()
    (repo / "docs" / "note.md").write_text("# Note\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text("privacy:\n  repo_posture: private_may_publish\n", encoding="utf-8")
    cns_privacy.pin_repo_privacy_posture(repo, "private_may_publish", update_config=False)
    cns_privacy.add_privacy_exception(repo, "docs/note.md", "PRIV-02", "human approved", caller_surface="dashboard_human")

    ctx = cns_site._RepoContext(
        repo_id="pub_banner_repo",
        raw_repo_id="pub_banner_repo",
        repo_name="pub_banner_repo",
        repo_root=repo,
        config_path=repo / "eos" / "cns_repo_config.yaml",
        extra_streams_path=None,
        exclude_private=True,
        requested_writable=False,
        forced_readonly=False,
        trust_status="trusted",
        trust_warnings=[],
        csrf_token="test-csrf",
        cache_ttl_seconds=1.0,
        epic_mod=epic_mod,
        is_multi_repo=False,
    )
    payload = cns_site._collect_privacy_posture_payload(ctx)
    assert payload["ok"] is True
    assert payload["exceptions"] == []
    assert "ledger_path" not in payload["pin"]
    assert ".eos-local/" not in payload["banner"]
    assert "internal/private/" not in payload["banner"]
    assert "Active exceptions" not in payload["banner"]
    assert payload["banner"] == "SwarmCNS Privacy Posture: private_may_publish"


def test_custom_stream_crud_preserves_pinned_public_posture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Delta Verifier P1 regression: creating & deleting a custom stream on a pinned public repo preserves repo_posture='public'."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("CNS_HOME", str(home))
    repo = tmp_path / "pinned_pub_crud"
    (repo / "eos").mkdir(parents=True)
    (repo / "specs").mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    cfg_path = repo / "eos" / "cns_repo_config.yaml"
    cfg_path.write_text("privacy:\n  repo_posture: public\nstreams:\n  - id: epics\n    kind: epics_dir\n    path: specs\n", encoding="utf-8")
    cns_privacy.pin_repo_privacy_posture(repo, "public", update_config=False)
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    ctx = cns_site._RepoContext(
        repo_id="pinned_pub_crud",
        raw_repo_id="pinned_pub_crud",
        repo_name="pinned_pub_crud",
        repo_root=repo,
        config_path=cfg_path,
        extra_streams_path=None,
        exclude_private=False,
        requested_writable=True,
        forced_readonly=False,
        trust_status="trusted",
        trust_warnings=[],
        csrf_token="test-csrf",
        cache_ttl_seconds=1.0,
        epic_mod=epic_mod,
        is_multi_repo=False,
    )
    created = cns_site._create_custom_stream(ctx, {"title": "Docs Stream", "id": "docs-stream"}, epic_mod=epic_mod)
    assert created["ok"] is True
    pin_after_create = cns_privacy.verify_repo_privacy_pin(repo)
    assert pin_after_create["valid"] is True, pin_after_create
    assert pin_after_create["repo_posture"] == "public"

    deleted = cns_site._delete_custom_stream(ctx, {"stream_id": "docs-stream", "confirm": True}, epic_mod=epic_mod)
    assert deleted["ok"] is True
    pin_after_delete = cns_privacy.verify_repo_privacy_pin(repo)
    assert pin_after_delete["valid"] is True, pin_after_delete
    assert pin_after_delete["repo_posture"] == "public"
