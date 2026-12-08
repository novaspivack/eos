"""Comprehensive tests for S2-01: Dashboard Privacy Controls, Safe Move-to-Private,
Collapsible Dirty Worktree Diff Drawer, Static/Public Export Exclusion, and 14-Language i18n + RTL.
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
import threading
import urllib.parse
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
ASSETS_DIR = FRAMEWORK / "site_assets"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_control  # noqa: E402
import eos_diff  # noqa: E402
import eos_doctor  # noqa: E402
import eos_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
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
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host: str | None = None,
) -> tuple[int, Any]:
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
    return resp.status, resp_body.decode("utf-8", errors="replace")


def _setup_repo(tmp_path: Path, name: str = "dash_repo") -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    repo.mkdir()
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("GREETING = 'hello'\ndef greet():\n    return GREETING\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    install_mod.install(repo, with_starter=True)
    (repo / ".gitignore").write_text("\n".join(eos_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_path.write_text(
        f"repo_id: {name}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Test Epic", light=False, scope="Dashboard privacy & diff tests")
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Blocked Dirty Card",
        "S1",
        depends_on=[],
        decisions=[],
        spec=[],
        evidence=[],
        scope="Worktree dirty triage card",
        status="todo",
    )
    epic_mod.new_card(
        ep,
        "S1-02",
        "Card To Move Private",
        "S1",
        depends_on=[],
        decisions=[],
        spec=[],
        evidence=[],
        scope="Sensitive CRM follow-up",
        status="todo",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "Initial repo setup")
    return repo, ep


def _add_private_stream(
    repo: Path,
    *,
    stream_id: str = "crm-private",
    epic_id: str = "EPIC_090_CRM",
    rel_epic_dir: str = ".eos-local/streams/crm-private/EPIC_090_CRM",
    private_flag: bool = True,
) -> Path:
    ep_dir = repo / rel_epic_dir
    epic_mod.init_epic(ep_dir, epic_id, "Private CRM Stream", light=False, scope="Local-only CRM")
    local_cfg = repo / ".eos-local" / "eos_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    existing = ""
    if local_cfg.is_file():
        existing = local_cfg.read_text(encoding="utf-8")
    entry = (
        f"  - id: {stream_id}\n"
        f"    title: {stream_id}\n"
        "    kind: epic_stream\n"
        "    category: crm\n"
        f"    path: {rel_epic_dir}\n"
        f"    private: {'true' if private_flag else 'false'}\n"
    )
    if existing.strip():
        local_cfg.write_text(existing.rstrip() + "\n" + entry, encoding="utf-8")
    else:
        local_cfg.write_text("streams:\n" + entry, encoding="utf-8")
    return ep_dir


# ---------------------------------------------------------------------------
# 1. GET /api/card/dirty-diff & Static/Public Export Exclusion
# ---------------------------------------------------------------------------


def test_dirty_diff_api_live_redaction_states_and_export_exclusion(tmp_path: Path) -> None:
    repo, ep = _setup_repo(tmp_path, "dirty_diff_repo")
    linked_wt = tmp_path / "wt_s1_01"
    _git(repo, "worktree", "add", "-b", "feat/s1-01", str(linked_wt))

    secret_val = "sk-" + "ZyXwVuTsRqPoNmLkJiHgFeDcBa987654"
    marker_val = "DIRTY_DIFF_UNIQUE_SECRET_MARKER_XYZ_987"
    (linked_wt / "src" / "app.py").write_text(
        f"GREETING = '{marker_val}'\nAPI_KEY = \"{secret_val}\"\ndef greet():\n    return GREETING\n",
        encoding="utf-8",
    )
    (linked_wt / ".env").write_text("TOP_SECRET_ENV=should_never_leak_999\n", encoding="utf-8")

    # Claim and force-reclaim as blocked with dirty worktree metadata
    epic_mod.claim_card(
        ep,
        "S1-01",
        agent="worker-a",
        worktree=str(linked_wt),
        branch="feat/s1-01",
    )
    with epic_mod.epic_lock(ep):
        epic_mod._set_status_unlocked(
            ep,
            "S1-01",
            "blocked",
            "Reclaimed stalled dirty card",
            clear_agent=True,
            claim_epoch=2,
        )

    # Second repo for multi-repo ?repo= testing
    repo2, ep2 = _setup_repo(tmp_path, "second_repo")
    (repo2 / "src" / "app.py").write_text("GREETING = 'repo2_dirty'\n", encoding="utf-8")
    with epic_mod.epic_lock(ep2):
        epic_mod._set_status_unlocked(
            ep2,
            "S1-01",
            "blocked",
            "Repo2 dirty",
            worktree=str(repo2),
            branch="main",
            claim_epoch=1,
        )

    srv = eos_site.create_live_server(
        repo,
        port=0,
        writable=False,
        repos=[repo, repo2],
        epic_mod=epic_mod,
    )
    try:
        # 1. Valid live dirty diff on primary repo
        st, data = _dispatch(srv, "GET", f"/api/card/dirty-diff?epic={ep.name}&card=S1-01")
        assert st == 200
        assert data["ok"] is True
        assert data["source"] == "live"
        assert data["branch"] == "feat/s1-01"
        assert data["claim_epoch"] == 2
        assert data["total_files"] >= 2
        assert marker_val in data["diff_text"]
        assert secret_val not in json.dumps(data)
        assert "should_never_leak_999" not in json.dumps(data)
        assert eos_diff.REDACTED_SECRET_MARKER in data["diff_text"]
        assert eos_diff.SENSITIVE_FILE_MARKER in data["diff_text"]
        assert data["redaction_count"] >= 2
        assert any(f["path"] == ".env" and f["sensitive"] is True for f in data["files"])
        assert any("git diff" in cmd for cmd in data["hint_commands"])

        # 2. Multi-repo via ?repo= and /api/repos/<repo>/
        st2, data2 = _dispatch(srv, "GET", f"/api/card/dirty-diff?epic={ep2.name}&card=S1-01&repo=second_repo")
        assert st2 == 200 and "repo2_dirty" in data2["diff_text"]
        st3, data3 = _dispatch(srv, "GET", f"/api/repos/second_repo/card/dirty-diff?epic={ep2.name}&card=S1-01")
        assert st3 == 200 and "repo2_dirty" in data3["diff_text"]

        # 3. Missing selectors / unknown epic or card / unknown repo / bad host
        assert _dispatch(srv, "GET", "/api/card/dirty-diff")[0] == 400
        assert _dispatch(srv, "GET", "/api/card/dirty-diff?epic=EPIC_001_TST&card=S9-99")[0] == 404
        assert _dispatch(srv, "GET", "/api/card/dirty-diff?epic=EPIC_001_TST&card=S1-01&repo=nope")[0] == 404
        assert _dispatch(srv, "GET", "/api/card/dirty-diff?epic=EPIC_001_TST&card=S1-01", host="evil.example")[0] == 403
    finally:
        srv.server_close()

    # 4. Honest states: remote, missing, outside boundary
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "leak.txt").write_text("OUTSIDE_LEAK_XYZ\n", encoding="utf-8")

    with epic_mod.epic_lock(ep):
        epic_mod._set_status_unlocked(ep, "S1-01", "blocked", "Remote wt", worktree="remote:/srv/wt")
    res_remote = eos_control.get_card_dirty_diff(repo, ep.name, "S1-01", epic_mod=epic_mod)
    assert res_remote["ok"] is False and res_remote["decision"] == "unavailable_remote"

    with epic_mod.epic_lock(ep):
        epic_mod._set_status_unlocked(ep, "S1-01", "blocked", "Missing wt", worktree=str(repo / "nonexistent_wt"))
    res_missing = eos_control.get_card_dirty_diff(repo, ep.name, "S1-01", epic_mod=epic_mod)
    assert res_missing["ok"] is False and res_missing["decision"] == "unavailable_missing"

    with epic_mod.epic_lock(ep):
        epic_mod._set_status_unlocked(ep, "S1-01", "blocked", "Outside wt", worktree=str(outside_dir))
    res_outside = eos_control.get_card_dirty_diff(repo, ep.name, "S1-01", epic_mod=epic_mod)
    assert res_outside["ok"] is False and res_outside["decision"] == "deny_outside_worktree_boundary"
    assert "OUTSIDE_LEAK_XYZ" not in json.dumps(res_outside)

    # Restore valid linked worktree on card and verify ZERO diff leakage in static build & public export
    with epic_mod.epic_lock(ep):
        epic_mod._set_status_unlocked(ep, "S1-01", "blocked", "Restore wt", worktree=str(linked_wt))

    static_out = tmp_path / "static_site"
    build_res = eos_site.build_site(repo, static_out, epic_mod=epic_mod)
    index_html = Path(build_res["index_path"]).read_text(encoding="utf-8")
    snap_json = Path(build_res["snapshot_path"]).read_text(encoding="utf-8")
    assert marker_val not in index_html
    assert marker_val not in snap_json
    assert secret_val not in index_html
    assert "should_never_leak_999" not in index_html
    assert '"dirty_diff_api":null' in index_html.replace(" ", "")
    assert '"card_move_private_api":null' in index_html.replace(" ", "")

    pub_out = tmp_path / "public_site"
    pub_res = eos_site.export_public_progress(repo, pub_out, with_embed=True, epic_mod=epic_mod)
    for key in ("status_path", "widget_path", "embed_path"):
        txt = Path(pub_res[key]).read_text(encoding="utf-8")
        assert marker_val not in txt
        assert secret_val not in txt
        assert "should_never_leak_999" not in txt
        assert "/api/card/dirty-diff" not in txt
        assert "/api/card/move-to-private" not in txt


def test_dirty_diff_excluded_when_serve_exclude_private(tmp_path: Path) -> None:
    repo, _ep = _setup_repo(tmp_path, "priv_excl_repo")
    priv_ep_dir = _add_private_stream(repo, stream_id="crm-priv", epic_id="EPIC_090_CRM")
    priv_ep = epic_mod.load_epic(priv_ep_dir)
    epic_mod.new_card(
        priv_ep,
        "CRM-01",
        "Secret CRM Card",
        "CRM",
        depends_on=[],
        decisions=[],
        spec=[],
        evidence=[],
        scope="Secret scope",
        status="blocked",
    )

    srv = eos_site.create_live_server(repo, port=0, exclude_private=True, writable=False, epic_mod=epic_mod)
    try:
        st, data = _dispatch(srv, "GET", f"/api/card/dirty-diff?epic={priv_ep.name}&card=CRM-01")
        assert st == 403 and data["error"] == "forbidden_path"

        st_p, data_p = _dispatch(srv, "GET", "/api/privacy/streams")
        assert st_p == 200 and data_p["private_streams"] == [] and data_p.get("exclude_private") is True
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 2. GET /api/privacy/streams & POST /api/card/move-to-private
# ---------------------------------------------------------------------------


def test_privacy_streams_and_move_to_private_security_gates(tmp_path: Path) -> None:
    repo, ep = _setup_repo(tmp_path, "move_priv_repo")
    # Verified gitignored private stream (.eos-local/streams/ is in .gitignore)
    priv_ep_dir = _add_private_stream(
        repo,
        stream_id="crm-private",
        epic_id="EPIC_090_CRM",
        rel_epic_dir=".eos-local/streams/crm-private/EPIC_090_CRM",
        private_flag=True,
    )
    # Unignored "private" stream in tracked folder (must be refused!)
    unignored_ep_dir = _add_private_stream(
        repo,
        stream_id="fake-private-unignored",
        epic_id="EPIC_091_BAD",
        rel_epic_dir="specs/UNIGNORED_PRIV/EPIC_091_BAD",
        private_flag=True,
    )
    assert unignored_ep_dir.is_dir()

    # 1. Read-only server rejects POST /api/card/move-to-private with 405
    ro_srv = eos_site.create_live_server(repo, port=0, writable=False, epic_mod=epic_mod)
    try:
        st, data = _dispatch(
            ro_srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "crm-private", "confirm": True},
            headers={"X-EOS-CSRF": ro_srv.eos_csrf_token},
        )
        assert st == 405 and data["error"] == "read_only_server"
    finally:
        ro_srv.server_close()

    # 2. Writable server tests
    srv = eos_site.create_live_server(repo, port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-EOS-CSRF": srv.eos_csrf_token}

        # GET /api/privacy/streams lists both and marks gitignored status accurately
        st_list, list_data = _dispatch(srv, "GET", "/api/privacy/streams")
        assert st_list == 200 and list_data["ok"] is True
        by_sid = {s["id"]: s for s in list_data["private_streams"]}
        assert by_sid["crm-private"]["gitignored"] is True
        assert by_sid["crm-private"]["safe_destination"] is True
        assert by_sid["fake-private-unignored"]["gitignored"] is False
        assert by_sid["fake-private-unignored"]["safe_destination"] is False

        # CSRF rejection
        st_csrf, data_csrf = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "crm-private", "confirm": True},
            headers={"X-EOS-CSRF": "wrong-token"},
        )
        assert st_csrf == 403 and data_csrf["error"] == "invalid_csrf"

        # Host rejection
        st_host, data_host = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "crm-private", "confirm": True},
            headers=hdrs,
            host="attacker.example",
        )
        assert st_host == 403 and data_host["error"] == "invalid_host"

        # Refusal on tracked stream ('epics' has private: false)
        st_tr, data_tr = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "epics", "confirm": True},
            headers=hdrs,
        )
        assert st_tr == 400 and data_tr["error"] == "block_private_in_tracked_path"
        assert (ep.work / "S1-02.md").is_file()

        # Refusal on unignored private stream
        st_un, data_un = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "fake-private-unignored", "confirm": True},
            headers=hdrs,
        )
        assert st_un == 400 and data_un["error"] == "block_private_not_gitignored"
        assert (ep.work / "S1-02.md").is_file()

        # Refusal when confirm=False
        st_cf, data_cf = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "crm-private", "confirm": False},
            headers=hdrs,
        )
        assert st_cf == 400 and data_cf["error"] == "confirmation_required"

        # Refusal on claimed card (409)
        epic_mod.claim_card(ep, "S1-01", agent="active-worker")
        st_cl, data_cl = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-01", "target_stream_id": "crm-private", "confirm": True},
            headers=hdrs,
        )
        assert st_cl == 409 and data_cl["error"] == "card_claimed_by_agent"

        # Happy path: physically moves S1-02.md into gitignored private stream
        st_ok, data_ok = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "crm-private", "confirm": True},
            headers=hdrs,
        )
        assert st_ok == 200 and data_ok["ok"] is True
        res = data_ok["result"]
        assert res["stream_id"] == "crm-private"
        assert res["verified_gitignored"] is True
        assert not (ep.work / "S1-02.md").exists()
        dest_card = priv_ep_dir / "_eos" / "work" / "S1-02.md"
        assert dest_card.is_file()
        card_txt = dest_card.read_text(encoding="utf-8")
        assert "visibility: private" in card_txt
        assert "stream: crm-private" in card_txt

        # Verify GET /api/doc reads Markdown card inside .eos-local/streams/ when exclude_private=False,
        # while still returning 403 for internal .eos-local secrets/snapshots!
        rel_dest = dest_card.relative_to(repo).as_posix()
        st_doc_ok, data_doc_ok = _dispatch(srv, "GET", f"/api/doc?path={urllib.parse.quote(rel_dest)}")
        assert st_doc_ok == 200 and data_doc_ok["ok"] is True
        assert "visibility: private" in data_doc_ok["markdown"]

        (repo / ".eos-local" / "identity.json").write_text('{"uid":"u1"}\n', encoding="utf-8")
        (repo / ".eos-local" / "reclaim-diffs").mkdir(parents=True, exist_ok=True)
        (repo / ".eos-local" / "reclaim-diffs" / "snap.json").write_text('{"secret":"no"}\n', encoding="utf-8")
        for forbidden_rel in (".eos-local/identity.json", ".eos-local/reclaim-diffs/snap.json", "eos/eos_local_streams.yaml"):
            st_forb, data_forb = _dispatch(srv, "GET", f"/api/doc?path={urllib.parse.quote(forbidden_rel)}")
            assert st_forb == 403 and data_forb["error"] == "forbidden_path"

        # Verify exclude_private=True still denies private stream Markdown via /api/doc
        srv_ex = eos_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=True, epic_mod=epic_mod)
        try:
            st_doc_ex, data_doc_ex = _dispatch(srv_ex, "GET", f"/api/doc?path={urllib.parse.quote(rel_dest)}")
            assert st_doc_ex == 403 and data_doc_ex["error"] == "forbidden_path"
        finally:
            srv_ex.server_close()

        # Refusal on in-place move (already in destination stream)
        st_inp, data_inp = _dispatch(
            srv,
            "POST",
            "/api/card/move-to-private",
            body={"epic_id": "EPIC_090_CRM", "card_id": "S1-02", "target_stream_id": "crm-private", "confirm": True},
            headers=hdrs,
        )
        assert st_inp == 400 and data_inp["error"] == "block_private_in_tracked_path"
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 3. Unblock -> todo Action (Preserving Worktree Edits)
# ---------------------------------------------------------------------------


def test_unblock_to_todo_preserves_worktree_and_requires_confirm(tmp_path: Path) -> None:
    repo, ep = _setup_repo(tmp_path, "unblock_repo")
    linked_wt = tmp_path / "wt_unblock"
    _git(repo, "worktree", "add", "-b", "feat/unblock", str(linked_wt))
    dirty_file = linked_wt / "src" / "app.py"
    dirty_file.write_text("GREETING = 'uncommitted_keep_me'\n", encoding="utf-8")

    with epic_mod.epic_lock(ep):
        epic_mod._set_status_unlocked(
            ep,
            "S1-01",
            "blocked",
            "Stalled dirty",
            worktree=str(linked_wt),
            branch="feat/unblock",
            claim_epoch=1,
        )

    srv = eos_site.create_live_server(repo, port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-EOS-CSRF": srv.eos_csrf_token}

        # Must refuse without confirm=True
        st_no, data_no = _dispatch(
            srv,
            "POST",
            "/api/action",
            body={"action": "unblock_to_todo", "payload": {"epic_id": ep.name, "card_id": "S1-01"}},
            headers=hdrs,
        )
        assert st_no == 400 and data_no["error"] == "confirmation_required"

        # Confirmed unblock moves card blocked -> todo and preserves dirty worktree edits!
        st_ok, data_ok = _dispatch(
            srv,
            "POST",
            "/api/action",
            body={"action": "unblock_to_todo", "payload": {"epic_id": ep.name, "card_id": "S1-01", "confirm": True}},
            headers=hdrs,
        )
        assert st_ok == 200 and data_ok["ok"] is True
        assert data_ok["result"]["status"] == "todo"
        assert "uncommitted_keep_me" in dirty_file.read_text(encoding="utf-8")
        card_after = epic_mod.parse_card(ep.work / "S1-01.md")
        assert card_after.status == "todo"
        assert card_after.opt("worktree") == str(linked_wt)

        # Calling again when already todo refuses with card_not_blocked
        st_again, data_again = _dispatch(
            srv,
            "POST",
            "/api/action",
            body={"action": "unblock_to_todo", "payload": {"epic_id": ep.name, "card_id": "S1-01", "confirm": True}},
            headers=hdrs,
        )
        assert st_again == 400 and data_again["error"] == "card_not_blocked"
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 4. Live TCP Loopback HTTP Test (Gate G2 outside sandbox)
# ---------------------------------------------------------------------------


def test_live_http_server_dirty_diff_and_move_to_private(tmp_path: Path) -> None:
    repo, ep = _setup_repo(tmp_path, "live_http_repo")
    _add_private_stream(repo, stream_id="crm-private", epic_id="EPIC_090_CRM")
    (repo / "src" / "app.py").write_text("GREETING = 'live_tcp_dirty'\n", encoding="utf-8")
    with epic_mod.epic_lock(ep):
        epic_mod._set_status_unlocked(ep, "S1-01", "blocked", "Dirty blocked", worktree=str(repo), branch="main")

    srv = eos_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    host, port = srv.server_address[:2]
    try:
        conn = http.client.HTTPConnection(host, port, timeout=5)
        try:
            conn.request("GET", f"/api/card/dirty-diff?epic={ep.name}&card=S1-01")
            resp = conn.getresponse()
            body = json.loads(resp.read().decode("utf-8"))
        except (PermissionError, OSError) as exc:
            pytest.skip(f"Loopback TCP connect blocked by sandbox: {exc}")
        finally:
            conn.close()

        assert resp.status == 200
        assert "live_tcp_dirty" in body["diff_text"]

        conn2 = http.client.HTTPConnection(host, port, timeout=5)
        try:
            payload = json.dumps(
                {"epic_id": ep.name, "card_id": "S1-02", "target_stream_id": "crm-private", "confirm": True}
            ).encode("utf-8")
            conn2.request(
                "POST",
                "/api/card/move-to-private",
                body=payload,
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(len(payload)),
                    "X-EOS-CSRF": srv.eos_csrf_token,
                },
            )
            resp2 = conn2.getresponse()
            body2 = json.loads(resp2.read().decode("utf-8"))
        finally:
            conn2.close()
        assert resp2.status == 200 and body2["ok"] is True
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=2)


# ---------------------------------------------------------------------------
# 5. Frontend Asset Safety, RTL CSS, and Node VM DOM/XSS Verification
# ---------------------------------------------------------------------------


def test_frontend_css_rtl_and_node_safe_dom_rendering() -> None:
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    assert "[dir=\"rtl\"] .dirty-diff-code" in css_text
    assert "direction: ltr;" in css_text
    assert "unicode-bidi: isolate;" in css_text

    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed")

    node_script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const arCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/ar.json", "utf8"));
const heCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/he.json", "utf8"));
const bundles = { en: enCatalog, ar: arCatalog, he: heCatalog };

function createEnv() {
  const byId = new Map();
  const makeEl = (tag, props = {}) => {
    let htmlBuf = "";
    const el = {
      tagName: String(tag).toUpperCase(),
      id: props.id || "",
      className: props.className || "",
      hidden: Boolean(props.hidden),
      open: false,
      value: "",
      textContent: "",
      children: [],
      attrs: {},
      dataset: props.dataset || {},
      style: {},
      get innerHTML() { return htmlBuf; },
      set innerHTML(val) {
        htmlBuf = String(val == null ? "" : val);
        if (htmlBuf.includes("<img") || htmlBuf.includes("<script")) {
          throw new Error("Unsafe HTML injection detected via innerHTML: " + htmlBuf.slice(0, 120));
        }
      },
      setAttribute(k, v) { this.attrs[k] = String(v); },
      getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
      appendChild(c) { c.parentNode = this; this.children.push(c); return c; },
      removeChild(c) {
        const idx = this.children.indexOf(c);
        if (idx >= 0) this.children.splice(idx, 1);
      },
      remove() { if (this.id) byId.delete(this.id); },
      focus() {},
      addEventListener() {},
      querySelector() { return null; },
      querySelectorAll() { return []; },
      classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    };
    Object.assign(el, props);
    if (el.id) byId.set(el.id, el);
    return el;
  };
  const root = makeEl("html", { lang: "en-US", dir: "ltr" });
  const body = makeEl("body");
  const tabsBar = makeEl("div", { className: "tabs-bar" });
  const navTabs = makeEl("nav", { className: "tabs" });
  for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
    navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
  }
  tabsBar.appendChild(navTabs);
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
    "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner",
    "popoutHeaderBar", "popoutRepoName", "popoutTabTitle", "popoutAutoRefreshWrap",
    "popoutAutoRefreshChk", "popoutLiveBadge", "dockBackBtn", "popoutActiveBanner"
  ]) {
    body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
  }
  const doc = {
    body,
    documentElement: root,
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => {
      if (sel === ".tabs-bar") return tabsBar;
      if (sel === "main.main") return mainEl;
      return null;
    },
    querySelectorAll: () => [],
    addEventListener() {},
  };
  const win = {
    location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    __EOS_SNAPSHOT__: { meta: { repo_id: "r", counts: {} }, streams: [], epics: [], items: [], decisions: [], owner_inbox: [], dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] }, audit: {} },
    __EOS_RUNTIME__: { live_api: "/api/snapshot.json", writable: true, action_api: "/api/action", dirty_diff_api: "/api/card/dirty-diff" },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: enCatalog,
    __EOS_I18N_BUNDLES__: bundles,
    addEventListener() {},
  };
  const sandbox = {
    window: win, document: doc, navigator: { languages: ["en-US"], language: "en-US" },
    localStorage: win.localStorage, history: win.history, HTMLDialogElement: function() {},
    AbortController, ResizeObserver: class { observe() {} disconnect() {} },
    URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
    setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {}, console,
    module: { exports: {} },
  };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
  return { app: sandbox.module.exports, doc, makeEl };
}

function collectText(node, acc = []) {
  if (node.textContent) acc.push(node.textContent);
  for (const ch of (node.children || [])) collectText(ch, acc);
  return acc;
}
function findAll(node, pred, acc = []) {
  if (pred(node)) acc.push(node);
  for (const ch of (node.children || [])) findAll(ch, pred, acc);
  return acc;
}

async function run() {
  const { app, doc, makeEl } = createEnv();

  // 1. Privacy badges localized in EN and AR
  assert(app.renderPrivacyBadgeHtml(true).includes(enCatalog["privacy.badge_private"]));
  assert(app.renderPrivacyBadgeHtml(false).includes(enCatalog["privacy.badge_tracked"]));
  await app.setLocale("ar");
  assert.strictEqual(doc.documentElement.dir, "rtl");
  assert(app.renderPrivacyBadgeHtml(true).includes(arCatalog["privacy.badge_private"]));
  assert(app.renderPrivacyBadgeHtml(false).includes(arCatalog["privacy.badge_tracked"]));

  // 2. Dirty diff safe DOM rendering (no innerHTML injection, RTL LTR isolation, unblock bar)
  const host = makeEl("div", { id: "inspDirtyDiffBody" });
  const xssSnippet = "+const p = '<img src=x onerror=alert(1)>';";
  const payload = {
    ok: true,
    source: "live",
    worktree: "/tmp/wt",
    branch: "feat/x",
    claim_epoch: 3,
    total_files: 2,
    shown_files: 2,
    omitted_files: 0,
    total_lines: 4,
    shown_lines: 4,
    omitted_lines: 0,
    truncated: true,
    redaction_count: 1,
    files: [
      { path: "src/<evil>.js", status: "M", added: 1, removed: 0, binary: false, sensitive: false },
      { path: ".env", status: "??", added: 1, removed: 0, binary: false, sensitive: true },
    ],
    diff_text: `diff --git a/src/<evil>.js b/src/<evil>.js\n@@ -1 +1 @@\n${xssSnippet}\n[SENSITIVE FILE — CONTENT REDACTED]`,
    hint_commands: ["cd /tmp/wt && git diff"],
  };
  app.renderDirtyDiffDom(host, payload, { uid: "EPIC_001/S1-01", epic_id: "EPIC_001", id: "S1-01", status: "blocked", claimed: false });
  const allText = collectText(host).join("\n");
  assert(allText.includes(xssSnippet), "XSS literal must appear safely as textContent");
  assert(allText.includes(arCatalog["inspector.dirty_diff_sensitive_badge"]));
  assert(allText.includes(arCatalog["inspector.btn_unblock_todo"]));

  const codeBlocks = findAll(host, (n) => n.className === "dirty-diff-code");
  assert.strictEqual(codeBlocks.length, 1);
  assert.strictEqual(codeBlocks[0].getAttribute("dir"), "ltr", "Diff code container must force dir=ltr in RTL");

  await app.setLocale("he");
  assert.strictEqual(doc.documentElement.dir, "rtl");
  app.renderDirtyDiffDom(host, { ok: false, decision: "unavailable_remote" }, { uid: "EPIC_001/S1-01", status: "blocked" });
  assert(collectText(host).join("\n").includes(heCatalog["inspector.dirty_diff_unavailable_remote"]));

  console.log("NODE_S2_01_SAFE_DOM_AND_RTL_OK");
}

run().catch((e) => { console.error(e); process.exit(1); });
'''
    proc = subprocess.run([node_bin, "-"], input=node_script, cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "NODE_S2_01_SAFE_DOM_AND_RTL_OK" in proc.stdout
