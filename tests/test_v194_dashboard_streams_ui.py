"""Tests for EOS v1.9.4 S3-01: 14-Language RTL Dashboard Settings -> Streams UI,
GET/POST /api/streams/settings, /api/stream/create card_id_prefix,
POST /api/card/status (Mark Done + Human Override vs Master Policy Lock),
10s Trash/Archive Undo, Inbox quick trash, confirm_verified_delete, and
swapped private-stream i18n copy fix across all 14 locales.
"""

from __future__ import annotations

import http.client
import io
import json
import os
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
import cns_privacy  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)
EXPECTED_LOCALES = (
    "en", "es", "fr", "de", "pt", "ja", "zh", "zh-TW", "ar", "ko", "hi", "it", "nl", "he",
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
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MCP_CLIENT", raising=False)
    monkeypatch.delenv("CNS_ACTOR_KIND", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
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


def _make_repo(tmp_path: Path, *, skeptic_auto_on_done: bool = False) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\neos/cns_local_streams.yaml\n", encoding="utf-8")
    (repo / "eos").mkdir()
    cfg: dict[str, Any] = {
        "repo_id": "streams-ui-repo",
        "approval_authority": "Owner",
        "worktree": {"enabled": False},
        "validate": {"worktree_check": False},
        "streams": [
            {
                "id": "epics",
                "title": "Epics",
                "kind": "epic_stream",
                "stream_kind": "delivery_epic",
                "path": "specs/EPIC_001_ALP",
                "private": False,
            },
            {
                "id": "crm",
                "title": "CRM",
                "kind": "epic_stream",
                "stream_kind": "standing_stream",
                "path": "crm/EPIC_002_CRM",
                "private": False,
            },
        ],
    }
    if skeptic_auto_on_done:
        cfg["skeptic"] = {"auto_on_done": True, "reopen_on_defect": True}
    (repo / "eos" / "cns_repo_config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    (repo / "README.md").write_text("# streams-ui-repo\n", encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_ALP"
    epic_mod.init_epic(ep_dir, "EPIC_001_ALP", "Alpha Core", light=False, scope="Core work.")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Open Code Card",
        "S1",
        None,
        "backend",
        None,
        None,
        [],
        [],
        [],
        [],
        "Needs verification before closing.",
        status="todo",
        owns_paths=["framework/demo.py"],
    )
    s102_path = epic_mod.new_card(
        ep,
        "S1-02",
        "Verified Done Card",
        "S1",
        None,
        "backend",
        None,
        None,
        [],
        [],
        [],
        [],
        "Already verified.",
        status="done",
    )
    s102_txt = s102_path.read_text(encoding="utf-8")
    _fm, _b, s102_fm_lines = epic_mod.split_front_matter(s102_txt)
    s102_lines = s102_txt.split("\n")
    epic_mod.set_front_matter(s102_lines, s102_fm_lines, {"skeptic_by": "verifier"}, s102_path.name)
    s102_path.write_text("\n".join(s102_lines), encoding="utf-8")
    epic_mod.render_epic(ep)

    # Standing non-code stream (CRM)
    crm_dir = repo / "crm" / "EPIC_002_CRM"
    epic_mod.init_epic(crm_dir, "EPIC_002_CRM", "CRM Ledger", light=True, scope="Contacts ledger.")
    crm_ep = epic_mod.load_epic(crm_dir)
    epic_mod.new_card(
        crm_ep,
        "CRM-01",
        "Partner Follow-up",
        "CRM",
        None,
        "ops",
        None,
        None,
        [],
        [],
        [],
        [],
        "Follow up with partner.",
        status="todo",
    )

    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml", "README.md", "specs/", "crm/")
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


def test_streams_settings_get_post_gates_pin_refresh_and_private_isolation(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    pin_init = cns_privacy.pin_repo_privacy_posture(repo, "private_may_publish", by="owner", update_config=True)
    assert pin_init["ok"] is True

    # Seed a private stream in .eos-local/cns_local_streams.yaml
    priv_ep = repo / ".eos-local" / "streams" / "sec-ops" / "EPIC_003_SEC"
    epic_mod.init_epic(priv_ep, "EPIC_003_SEC", "Secret Ops", light=True, scope="Private security ops.")
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "sec-ops",
                        "title": "Secret Ops",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/sec-ops/EPIC_003_SEC",
                        "private": True,
                        "custom": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    wr_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=False, epic_mod=epic_mod)
    ro_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=False, epic_mod=epic_mod)
    pub_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic_mod)
    try:
        # 1. GET /api/streams/settings returns public + private streams
        st, payload = _dispatch(wr_srv, "GET", "/api/streams/settings")
        assert st == 200 and payload["ok"] is True
        by_id = {s["id"]: s for s in payload["streams"]}
        assert "epics" in by_id
        assert "inbox" in by_id
        assert "sec-ops" in by_id
        assert by_id["sec-ops"]["private"] is True
        assert by_id["sec-ops"]["storage_path"] == ".eos-local/cns_local_streams.yaml"
        assert by_id["epics"]["storage_path"] == "eos/cns_repo_config.yaml"
        assert by_id["inbox"]["auto_dispatch"] is False
        assert by_id["inbox"]["auto_dispatch_locked"] is True

        # 2. exclude_private=True hides private streams & blocks POST to private streams
        st_pub, pub_payload = _dispatch(pub_srv, "GET", "/api/streams/settings")
        assert st_pub == 200 and pub_payload["exclude_private"] is True
        pub_ids = {s["id"] for s in pub_payload["streams"]}
        assert "sec-ops" not in pub_ids
        assert "inbox" not in pub_ids
        assert "epics" in pub_ids

        st_priv_deny, deny_body = _dispatch(
            pub_srv,
            "POST",
            "/api/streams/settings",
            body={"stream_id": "sec-ops", "updates": {"skeptic_policy": "skip"}},
            headers={"X-SwarmCNS-CSRF": pub_srv.cns_csrf_token},
        )
        assert st_priv_deny == 403 and deny_body["error"] == "forbidden_path"

        # 3. Host / CSRF / readonly gates
        st_host, _ = _dispatch(
            wr_srv,
            "POST",
            "/api/streams/settings",
            body={"stream_id": "epics", "updates": {"human_fast_trash": True}},
            headers={"X-SwarmCNS-CSRF": wr_srv.cns_csrf_token},
            host="evil.example:8765",
        )
        assert st_host == 403

        st_csrf, _ = _dispatch(
            wr_srv,
            "POST",
            "/api/streams/settings",
            body={"stream_id": "epics", "updates": {"human_fast_trash": True}},
            headers={"X-SwarmCNS-CSRF": "wrong-token"},
        )
        assert st_csrf == 403

        st_ro, _ = _dispatch(
            ro_srv,
            "POST",
            "/api/streams/settings",
            body={"stream_id": "epics", "updates": {"human_fast_trash": True}},
            headers={"X-SwarmCNS-CSRF": ro_srv.cns_csrf_token},
        )
        assert st_ro == 405

        # 4. Save public stream settings -> persists to cns_repo_config.yaml AND refreshes valid pin
        hdrs = {"X-SwarmCNS-CSRF": wr_srv.cns_csrf_token}
        st_save_pub, res_pub = _dispatch(
            wr_srv,
            "POST",
            "/api/streams/settings",
            body={
                "stream_id": "epics",
                "updates": {
                    "card_id_prefix": "ENG",
                    "skeptic_policy": "require",
                    "human_fast_trash": True,
                },
            },
            headers=hdrs,
        )
        assert st_save_pub == 200 and res_pub["ok"] is True
        assert res_pub["settings"]["card_id_prefix"] == "ENG"
        assert res_pub["settings"]["skeptic_policy"] == "require"
        assert res_pub["settings"]["human_fast_trash"] is True

        tracked_doc = yaml.safe_load((repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
        assert tracked_doc["stream_settings"]["epics"]["card_id_prefix"] == "ENG"
        pin_after = cns_privacy.verify_repo_privacy_pin(repo)
        assert pin_after["pinned"] is True and pin_after["valid"] is True

        # 5. Save private stream settings -> persists ONLY to .eos-local/cns_local_streams.yaml
        st_save_priv, res_priv = _dispatch(
            wr_srv,
            "POST",
            "/api/streams/settings",
            body={
                "stream_id": "sec-ops",
                "updates": {"card_id_prefix": "SEC", "skeptic_policy": "skip_non_code"},
            },
            headers=hdrs,
        )
        assert st_save_priv == 200 and res_priv["settings"]["card_id_prefix"] == "SEC"
        local_doc = yaml.safe_load((repo / ".eos-local" / "cns_local_streams.yaml").read_text(encoding="utf-8"))
        assert local_doc["stream_settings"]["sec-ops"]["card_id_prefix"] == "SEC"
        tracked_doc_after = yaml.safe_load((repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
        assert "sec-ops" not in (tracked_doc_after.get("stream_settings") or {})

        # 6. Validation errors: inbox.auto_dispatch=True and reserved prefix
        st_inbox_bad, _ = _dispatch(
            wr_srv,
            "POST",
            "/api/streams/settings",
            body={"stream_id": "inbox", "updates": {"auto_dispatch": True}},
            headers=hdrs,
        )
        assert st_inbox_bad == 400

        st_pfx_bad, _ = _dispatch(
            wr_srv,
            "POST",
            "/api/streams/settings",
            body={"stream_id": "epics", "updates": {"card_id_prefix": "EPIC"}},
            headers=hdrs,
        )
        assert st_pfx_bad == 400
    finally:
        wr_srv.server_close()
        ro_srv.server_close()
        pub_srv.server_close()


def test_streams_settings_master_policy_lock_enforcement(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    master_dir = Path(os.environ["CNS_GLOBAL_HOME"])
    master_dir.mkdir(parents=True, exist_ok=True)
    (master_dir / "master_policy.yaml").write_text(
        yaml.safe_dump(
            {
                "skeptic": {
                    "auto_on_done": True,
                    "scope": "all",
                    "lock_even_for_human": True,
                },
                "lock": ["skeptic.auto_on_done", "skeptic.scope", "skeptic.lock_even_for_human"],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        st, payload = _dispatch(srv, "GET", "/api/streams/settings")
        assert st == 200
        by_id = {s["id"]: s for s in payload["streams"]}
        assert by_id["epics"]["locked_by_master_policy"] is True
        assert by_id["epics"]["lock_even_for_human"] is True

        st_deny, body_deny = _dispatch(
            srv,
            "POST",
            "/api/streams/settings",
            body={"stream_id": "epics", "updates": {"skeptic_policy": "skip"}},
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
        )
        assert st_deny == 403 and body_deny["code"] == "locked_by_master_policy"
    finally:
        srv.server_close()


def test_stream_create_persists_card_id_prefix_to_config_and_epic_md(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        # Invalid prefix fails 400 cleanly before creating dirs
        st_bad, body_bad = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Bad Stream", "card_id_prefix": "D"},
            headers=hdrs,
        )
        assert st_bad == 400 and body_bad["error"] == "invalid_card_id_prefix"
        assert not (repo / "specs" / "STREAMS" / "bad-stream").exists()

        # Public custom stream with valid prefix
        st_pub, body_pub = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Release Ops", "card_id_prefix": "REL", "private": False},
            headers=hdrs,
        )
        assert st_pub == 200 and body_pub["ok"] is True
        assert body_pub["stream"]["card_id_prefix"] == "REL"
        tracked = yaml.safe_load((repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
        pub_entry = next(s for s in tracked["streams"] if s["id"] == "release-ops")
        assert pub_entry["card_id_prefix"] == "REL"
        pub_epic_md = (repo / pub_entry["path"] / "_cns" / "EPIC.md").read_text(encoding="utf-8")
        assert "card_id_prefix: REL" in pub_epic_md

        # Private custom stream with valid prefix
        st_priv, body_priv = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Private Lab", "card_id_prefix": "LAB", "private": True},
            headers=hdrs,
        )
        assert st_priv == 200 and body_priv["stream"]["card_id_prefix"] == "LAB"
        _, local_cfg_path = cns_config.resolve_streams_target_files(repo_root=repo)
        local_cfg = yaml.safe_load(local_cfg_path.read_text(encoding="utf-8"))
        priv_entry = next(s for s in local_cfg["streams"] if s["id"] == "private-lab")
        assert priv_entry["card_id_prefix"] == "LAB"
        priv_epic_md = (repo / priv_entry["path"] / "_cns" / "EPIC.md").read_text(encoding="utf-8")
        assert "card_id_prefix: LAB" in priv_epic_md
        tracked_after = yaml.safe_load((repo / "eos" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
        assert all(s.get("id") != "private-lab" for s in (tracked_after.get("streams") or []))
    finally:
        srv.server_close()


def test_card_status_mark_done_override_and_master_lock(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, skeptic_auto_on_done=True)
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # 1. Blocked closing returns structured HTTP 409 skeptic_qa_blocked with can_human_override=True
        st_blk, body_blk = _dispatch(
            srv,
            "POST",
            "/api/card/status",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-01", "status": "done"},
            headers=hdrs,
        )
        assert st_blk == 409
        assert body_blk["code"] == "skeptic_qa_blocked"
        assert body_blk["can_human_override"] is True
        assert body_blk["locked_by_master_policy"] is False
        assert len(body_blk["reasons"]) >= 1

        # 2. Override without reason returns 400
        st_noreason, body_noreason = _dispatch(
            srv,
            "POST",
            "/api/card/status",
            body={
                "epic_id": "EPIC_001_ALP",
                "card_id": "S1-01",
                "status": "done",
                "override_skeptic": True,
                "confirm_override": True,
                "override_reason": "",
            },
            headers=hdrs,
        )
        assert st_noreason == 400 and body_noreason["code"] == "deny_override_missing_reason"

        # 3. Explicit human override succeeds and stamps honest provenance (never forges skeptic_by)
        st_ok, body_ok = _dispatch(
            srv,
            "POST",
            "/api/card/status",
            body={
                "epic_id": "EPIC_001_ALP",
                "card_id": "S1-01",
                "status": "done",
                "override_skeptic": True,
                "confirm_override": True,
                "override_reason": "Verified manually out of band",
            },
            headers=hdrs,
        )
        assert st_ok == 200 and body_ok["ok"] is True and body_ok["override_applied"] is True
        card_obj = epic_mod.parse_card(repo / "specs" / "EPIC_001_ALP" / "_cns" / "work" / "S1-01.md")
        assert card_obj.status == "done"
        assert card_obj.opt("skeptic_override_actor_kind") == "human"
        assert card_obj.opt("skeptic_override_reason") == "Verified manually out of band"
        assert card_obj.opt("skeptic_by") is None

        # 4. Non-code standing stream (CRM) closes cleanly without override
        st_crm, body_crm = _dispatch(
            srv,
            "POST",
            "/api/card/status",
            body={"epic_id": "EPIC_002_CRM", "card_id": "CRM-01", "status": "done"},
            headers=hdrs,
        )
        assert st_crm == 200 and body_crm["ok"] is True
    finally:
        srv.server_close()

    # 5. Master Policy lock_even_for_human=True denies human override
    repo2 = _make_repo(tmp_path / "locked_case", skeptic_auto_on_done=True)
    master_dir = Path(os.environ["CNS_GLOBAL_HOME"])
    master_dir.mkdir(parents=True, exist_ok=True)
    (master_dir / "master_policy.yaml").write_text(
        yaml.safe_dump(
            {
                "skeptic": {"auto_on_done": True, "lock_even_for_human": True},
                "lock": ["skeptic.auto_on_done", "skeptic.lock_even_for_human"],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    srv2 = cns_site.create_live_server(repo2, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs2 = {"X-SwarmCNS-CSRF": srv2.cns_csrf_token}
        st_b2, body_b2 = _dispatch(
            srv2,
            "POST",
            "/api/card/status",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-01", "status": "done"},
            headers=hdrs2,
        )
        assert st_b2 == 409
        assert body_b2["can_human_override"] is False
        assert body_b2["locked_by_master_policy"] is True

        st_ov2, body_ov2 = _dispatch(
            srv2,
            "POST",
            "/api/card/status",
            body={
                "epic_id": "EPIC_001_ALP",
                "card_id": "S1-01",
                "status": "done",
                "override_skeptic": True,
                "confirm_override": True,
                "override_reason": "Attempt anyway",
            },
            headers=hdrs2,
        )
        assert st_ov2 == 409
        assert body_ov2["can_human_override"] is False
        assert body_ov2["locked_by_master_policy"] is True
    finally:
        srv2.server_close()


def test_trash_verified_done_card_requires_confirm_and_restores(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        st_req, body_req = _dispatch(
            srv,
            "POST",
            "/api/cards/trash",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-02", "actor": "human"},
            headers=hdrs,
        )
        assert st_req == 409
        assert body_req["error"] == "deny_verified_delete_requires_confirm"
        assert body_req["requires_verified_delete_confirm"] is True
        assert (repo / "specs" / "EPIC_001_ALP" / "_cns" / "work" / "S1-02.md").is_file()

        st_ok, body_ok = _dispatch(
            srv,
            "POST",
            "/api/cards/trash",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-02", "actor": "human", "confirm_verified_delete": True},
            headers=hdrs,
        )
        assert st_ok == 200 and body_ok["ok"] is True
        assert (repo / "specs" / "EPIC_001_ALP" / "_cns" / "trash" / "S1-02.md").is_file()

        # Undo via restore
        st_rest, body_rest = _dispatch(
            srv,
            "POST",
            "/api/cards/restore",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-02", "actor": "human"},
            headers=hdrs,
        )
        assert st_rest == 200 and body_rest["ok"] is True
        assert (repo / "specs" / "EPIC_001_ALP" / "_cns" / "work" / "S1-02.md").is_file()
    finally:
        srv.server_close()


def test_all_14_locales_swapped_private_copy_fixed_and_rtl_css_present() -> None:
    for code in EXPECTED_LOCALES:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        title_val = cat["kanban.stream_private_title"]
        hint_val = cat["kanban.stream_private_hint"]
        assert "--include-private" not in title_val, f"{code}: stream_private_title still contains hint copy"
        assert "--include-private" in hint_val, f"{code}: stream_private_hint missing --include-private"

    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    for marker in (
        ".settings-tabs-bar",
        ".settings-tabs-segmented",
        ".streams-settings-card",
        ".stream-settings-row",
        "margin-inline-start:",
        "padding-inline-start:",
        "border-block-start:",
        ".skeptic-blocked-panel",
        '[dir="rtl"] .streams-settings-title-wrap',
    ):
        assert marker in css_text, f"Missing RTL/Streams CSS rule {marker!r}"


def test_node_frontend_4tab_settings_streams_override_undo_and_rtl(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, skeptic_auto_on_done=True)
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)
        _, streams_payload = _dispatch(srv, "GET", "/api/streams/settings")
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        st_blk, blocked_payload = _dispatch(
            srv,
            "POST",
            "/api/card/status",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-01", "status": "done"},
            headers=hdrs,
        )
        assert st_blk == 409
        st_ver_blk, verified_del_payload = _dispatch(
            srv,
            "POST",
            "/api/cards/trash",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-02", "actor": "human"},
            headers=hdrs,
        )
        assert st_ver_blk == 409

        node_script = rf'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const arCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/ar.json", "utf8"));
const bundles = {{ en: enCatalog, ar: arCatalog }};
const snap = {json.dumps(snap)};
const streamsPayload = {json.dumps(streams_payload)};
const blockedPayload = {json.dumps(blocked_payload)};
const verifiedDelPayload = {json.dumps(verified_del_payload)};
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
      const actM = htmlBuf.match(/class="[^"]*toast-action-btn[^"]*"[^>]*>([^<]+)</);
      if (actM) {{
        this._actionBtn = makeEl("button", {{ textContent: actM[1] }});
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
      if (sel === ".toast-action-btn") return this._actionBtn || null;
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
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "chatFabWrap", "chatFabBtn", "chatFabHideBtn", "inspectorDialog", "inspectorTitle", "inspectorBadges",
  "inspectorBody", "cmdPalette", "cmdPaletteInput", "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap",
  "exportMenuBtn", "exportDropdown", "toastStack", "topInboxBtn", "topInboxUnreadBadge",
  "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn", "portfolioCountBadge",
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner", "readonlyModeBanner",
  "panel-overview", "panel-kanban", "panel-epics", "panel-graphs", "panel-audit", "panel-chronology", "panel-board"
]) makeEl(id.includes("Dialog") ? "dialog" : "div", {{ id }});

const requests = [];
const sandbox = {{
  window: {{
    innerWidth: 1280,
    location: {{ hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" }},
    history: {{ replaceState() {{}} }},
    localStorage: {{ getItem: () => null, setItem() {{}}, removeItem() {{}} }},
    matchMedia: () => ({{ matches: false, addEventListener() {{}} }}),
    addEventListener() {{}},
    __EOS_SNAPSHOT__: snap,
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {{
      live_api: "/api/snapshot.json",
      writable: true,
      csrf_token: csrfToken,
      settings_api: "/api/settings",
      streams_settings_api: "/api/streams/settings",
      card_status_api: "/api/card/status",
      cards_trash_api: "/api/cards/trash",
      cards_restore_api: "/api/cards/restore",
      stream_create_api: "/api/stream/create",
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
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ provider: "local", model: "eos-local", providers: [{{ id: "local", label: "Local", requires_key: false }}] }}) }};
    }}
    if (url === "/api/streams/settings" && method === "GET") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => streamsPayload }};
    }}
    if (url === "/api/card/status" && method === "POST") {{
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfToken);
      if (!bodyObj.override_skeptic) {{
        return {{ ok: false, status: 409, headers: {{ get: () => null }}, json: async () => blockedPayload }};
      }}
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ ok: true, status: "done", snapshot: snap }}) }};
    }}
    if (url === "/api/cards/trash" && method === "POST") {{
      if (bodyObj.card_id === "S1-02" && !bodyObj.confirm_verified_delete) {{
        return {{ ok: false, status: 409, headers: {{ get: () => null }}, json: async () => verifiedDelPayload }};
      }}
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ ok: true, snapshot: snap }}) }};
    }}
    if (url === "/api/cards/restore" && method === "POST") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ ok: true, snapshot: snap }}) }};
    }}
    throw new Error("Unexpected fetch: " + method + " " + url);
  }},
  module: {{ exports: {{}} }},
}};
sandbox.HTMLDialogElement.prototype = {{ closedBy: "any" }};
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

(async () => {{
  // 1. 4-Tab Settings modal + RTL stream prefix/storage LTR isolation
  await app.__EOS_I18N_API__.setLocale("ar");
  await app.openSettingsModal();
  assert.strictEqual(root.dir, "rtl");
  assert.strictEqual(byId.get("settingsGeneralPanel").hidden, false);
  assert.strictEqual(byId.get("settingsPrivacyPanel").hidden, true);
  assert.strictEqual(byId.get("settingsStreamsPanel").hidden, true);
  assert.strictEqual(byId.get("settingsModelsPanel").hidden, true);
  assert(byId.get("eosSettingsForm"), "Models & AI tab preserves #eosSettingsForm");

  byId.get("settingsTabBtnStreams").click();
  assert.strictEqual(byId.get("settingsStreamsPanel").hidden, false);
  assert.strictEqual(byId.get("settingsGeneralPanel").hidden, true);
  assert.strictEqual(byId.get("settingsNewStreamBtn").textContent, arCatalog["settings.streams_new_btn"]);
  assert(byId.get("streamsSettingsList").children.length >= 2);
  // Check LTR isolation on stream prefix pill & storage path
  const walkAll = (n, out = []) => {{ out.push(n); (n.children || []).forEach((c) => walkAll(c, out)); return out; }};
  const nodes = walkAll(byId.get("streamsSettingsList"));
  const pfxPill = nodes.find((n) => n.dataset && n.dataset.streamPrefixPill === "epics");
  const storPath = nodes.find((n) => n.dataset && n.dataset.streamStoragePath === "epics");
  assert(pfxPill && pfxPill.getAttribute("dir") === "ltr", "Prefix pill must be LTR-isolated");
  assert(storPath && storPath.getAttribute("dir") === "ltr", "Storage path must be LTR-isolated");

  // 2. Mark Done blocked -> inline Skeptic override flow
  await app.markCardDoneRequest("EPIC_001_ALP", "S1-01", {{}});
  app.openItemInspector("EPIC_001_ALP/S1-01");
  assert(byId.get("inspSkepticBlockedPanel"), "Blocked panel rendered in inspector");
  assert(byId.get("inspOverrideDoneBtn"), "Human Override button rendered when allowed");
  await app.markCardDoneRequest("EPIC_001_ALP", "S1-01", {{
    override_skeptic: true,
    confirm_override: true,
    override_reason: "Approved in QA",
  }});
  assert(requests.some((r) => r.url === "/api/card/status" && r.bodyObj.override_skeptic === true && r.bodyObj.confirm_override === true));

  // 3. Trash verified done card triggers confirm_verified_delete flow + Undo on toast
  await app.cardLifecycleActionRequest("trash", "EPIC_001_ALP", "S1-02");
  assert(byId.get("verifiedDeleteConfirmBtn"), "Verified delete confirmation modal opened");
  byId.get("verifiedDeleteConfirmBtn").click();
  await new Promise((r) => setTimeout(r, 20));
  assert(requests.some((r) => r.url === "/api/cards/trash" && r.bodyObj.confirm_verified_delete === true));
  const toastNodes = byId.get("toastStack").children;
  const undoToast = toastNodes.find((n) => n._actionBtn && n._actionBtn.textContent === arCatalog["lifecycle.btn_undo"]);
  assert(undoToast, "Trash action must render 10s Undo toast button");
  undoToast._actionBtn.click();
  await new Promise((r) => setTimeout(r, 20));
  assert(requests.some((r) => r.url === "/api/cards/restore" && r.bodyObj.card_id === "S1-02"), "Clicking Undo must call /api/cards/restore");

  // 4. Inbox card renders quick trash button
  const inboxHtml = app.renderKanbanCard({{
    uid: "EPIC_INB/INB-01",
    id: "INB-01",
    epic_id: "EPIC_INB",
    item_kind: "card",
    stream_id: "inbox",
    title: "Inbox Drop",
    status: "todo",
    effective_status: "todo",
    claimed: false,
  }});
  assert(inboxHtml.includes('data-lifecycle-action="trash"'), "Inbox card must include quick trash button");

  console.log("NODE_STREAMS_SETTINGS_AND_LIFECYCLE_OK");
}})();
'''
        out = _run_node(node_script)
        assert "NODE_STREAMS_SETTINGS_AND_LIFECYCLE_OK" in out
    finally:
        srv.server_close()


def test_card_status_traversal_exclude_private_bypass_and_inbox_promote_custom_prefix(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _make_repo(tmp_path)
    pub_ep = repo / "specs" / "EPIC_001_ALP"

    priv_ep = repo / ".eos-local" / "streams" / "inbox" / "EPIC_009_INB"
    epic_mod.init_epic(priv_ep, "EPIC_009_INB", "Private Inbox", light=True)
    (priv_ep / "_cns" / "EPIC.md").write_text(
        (priv_ep / "_cns" / "EPIC.md").read_text(encoding="utf-8") + "\nprivate: true\nvisibility: private\n",
        encoding="utf-8",
    )
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "priv_sec",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/inbox/EPIC_009_INB",
                        "card_id_prefix": "PRV",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (priv_ep / "_cns" / "work" / "INB-001.md").write_text(
        "---\nid: INB-001\ntitle: Secret Inbox Item\nstage: INB\nstatus: todo\nvisibility: private\n---\n",
        encoding="utf-8",
    )
    # Symlink inside public work pointing to private card
    sym_card = pub_ep / "_cns" / "work" / "S1-99.md"
    sym_card.symlink_to(priv_ep / "_cns" / "work" / "INB-001.md")

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        for bad_cid in (
            "../../../.eos-local/streams/inbox/EPIC_009_INB/_eos/work/INB-001",
            "../EPIC",
            "S1-01\\..\\bad",
            "D-20261210-01",
        ):
            st, body = _dispatch(
                srv,
                "POST",
                "/api/card/status",
                body={"epic_id": "EPIC_001_ALP", "card_id": bad_cid, "status": "done", "note": "traverse"},
                headers=hdrs,
            )
            assert st == 400, f"Expected 400 for {bad_cid!r}, got {st}: {body}"
            assert body["error"] == "invalid_card_id"
        # Symlink inside public work pointing to private card is also blocked (403 forbidden_path under exclude_private)
        st_sym_priv, body_sym_priv = _dispatch(
            srv,
            "POST",
            "/api/card/status",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-99", "status": "done", "note": "sym"},
            headers=hdrs,
        )
        assert st_sym_priv == 403 and body_sym_priv["error"] == "forbidden_path"
        # Private card must remain untouched
        assert "status: todo" in (priv_ep / "_cns" / "work" / "INB-001.md").read_text(encoding="utf-8")
    finally:
        srv.server_close()

    # POST /api/inbox/promote accepts private/epic-local custom new_id prefix when exclude_private=False
    # and symlink card S1-99 is rejected with 400 invalid_card_id even when exclude_private=False
    import cns_control

    captured: dict[str, Any] = {}
    monkeypatch.setattr(
        cns_control,
        "promote_inbox_card",
        lambda repo_root, **kwargs: captured.update(kwargs) or {"ok": True, "src_card_id": kwargs["card_id"], "dest_uid": f"EPIC_009_INB/{kwargs['new_id']}"},
    )
    srv_full = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=False, epic_mod=epic_mod)
    try:
        st_sym, body_sym = _dispatch(
            srv_full,
            "POST",
            "/api/card/status",
            body={"epic_id": "EPIC_001_ALP", "card_id": "S1-99", "status": "done", "note": "sym"},
            headers={"X-SwarmCNS-CSRF": srv_full.cns_csrf_token},
        )
        assert st_sym == 400 and body_sym["error"] == "invalid_card_id"

        st_pr, body_pr = _dispatch(
            srv_full,
            "POST",
            "/api/inbox/promote",
            body={"card_id": "INB-001", "to_epic": "EPIC_009_INB", "new_id": "PRV-01", "confirm": True},
            headers={"X-SwarmCNS-CSRF": srv_full.cns_csrf_token},
        )
        assert st_pr == 200, body_pr
        assert captured.get("new_id") == "PRV-01"
    finally:
        srv_full.server_close()
