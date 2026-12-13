"""Regression tests for EOS v1.5.2 Dashboard, Privacy, Frontend JS/RTL, Init, Top, Replay & FinOps fixes."""

from __future__ import annotations

import http.client
import io
import json
import os
import re
import shutil
import site
import subprocess
import sys
import time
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

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_finops  # noqa: E402
import cns_finops_parsers  # noqa: E402
import cns_init  # noqa: E402
import cns_replay  # noqa: E402
import cns_site  # noqa: E402
import cns_top  # noqa: E402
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
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\nprivate-epics/\n", encoding="utf-8")
    (repo / "eos").mkdir(exist_ok=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump({"repo_id": name, "site": {"title": name}}, sort_keys=False),
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _create_epic(
    repo: Path,
    epic_id: str,
    *,
    rel_parent: str = "epics",
    private_epic_md: bool = False,
) -> Path:
    ep_dir = repo / rel_parent / epic_id
    (ep_dir / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (ep_dir / "specs").mkdir(parents=True, exist_ok=True)
    (ep_dir / "evidence").mkdir(parents=True, exist_ok=True)
    fm_lines = ["---", f"epic: {epic_id}", f"title: {epic_id} Title", "status: active"]
    if private_epic_md:
        fm_lines.append("private: true")
    fm_lines.append("---")
    (ep_dir / "_eos" / "EPIC.md").write_text("\n".join(fm_lines) + f"\n\n# {epic_id}\n", encoding="utf-8")
    (ep_dir / "_eos" / "STATE.md").write_text(f"# State {epic_id}\n", encoding="utf-8")
    (ep_dir / "_eos" / "DECISIONS.md").write_text(f"# Decisions {epic_id}\n", encoding="utf-8")
    return ep_dir


def _write_card(
    ep_dir: Path,
    cid: str,
    *,
    title: str = "",
    status: str = "todo",
    visibility: str | None = None,
    tags: list[str] | None = None,
    evidence: list[str] | None = None,
    evidence_hashes: dict[str, str] | None = None,
    worktree: str | None = None,
    branch: str | None = None,
    agent: str | None = None,
) -> Path:
    meta: dict[str, Any] = {
        "id": cid,
        "title": title or f"Card {cid}",
        "status": status,
        "stage": "S1",
        "priority": 1,
    }
    if visibility is not None:
        meta["visibility"] = visibility
    if tags is not None:
        meta["tags"] = tags
    if evidence is not None:
        meta["evidence"] = evidence
    if evidence_hashes is not None:
        meta["evidence_hashes"] = evidence_hashes
    if worktree is not None:
        meta["worktree"] = worktree
    if branch is not None:
        meta["branch"] = branch
    if agent is not None:
        meta["agent"] = agent
    p = ep_dir / "_eos" / "work" / f"{cid}.md"
    p.write_text(
        "---\n" + yaml.safe_dump(meta, sort_keys=False) + "---\n\n## Scope\nTest scope.\n",
        encoding="utf-8",
    )
    return p


def _dispatch(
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


def _extract_csrf_from_html(html_text: str) -> str:
    m = re.search(r'"csrf_token"\s*:\s*"([0-9a-f]+)"', html_text)
    assert m, "csrf_token missing from HTML"
    return m.group(1)


def _run_node(script: str) -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available")
    proc = subprocess.run(
        [node_bin, "-e", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


# ---------------------------------------------------------------------------
# 1. Privacy Parity Across streams.py, cns_site.py, and cns_control.py
# ---------------------------------------------------------------------------


def test_exclude_private_board_doc_and_mutating_routes_parity(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "priv_parity")
    pub_ep = _create_epic(repo, "EPIC_001_PUB", rel_parent="epics")
    priv_md_ep = _create_epic(repo, "EPIC_002_MDPRIV", rel_parent="epics", private_epic_md=True)
    priv_stream_ep = _create_epic(repo, "EPIC_003_STRPRIV", rel_parent="private-epics")
    priv_storage_ep = _create_epic(repo, "EPIC_004_CUSTPRIV", rel_parent=".eos-local/custom-priv")

    # Configure privacy policy (force_private_tags + private_storage_root) & epic_dir stream
    (repo / ".eos-local").mkdir(exist_ok=True)
    (repo / ".eos-local" / "privacy_policy.yaml").write_text(
        yaml.safe_dump(
            {
                "private_storage_root": ".eos-local/custom-priv",
                "force_private_tags": ["confidential"],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "secret-stream",
                        "title": "Secret Stream",
                        "kind": "epic_stream",
                        "epic_dir": "private-epics/EPIC_003_STRPRIV",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    _write_card(pub_ep, "S1-01", title="Public Task", status="todo")
    _write_card(pub_ep, "S1-02", title="Hidden Vis Task", status="todo", visibility="private")
    _write_card(pub_ep, "S1-03", title="Hidden Tag Task", status="todo", tags=["confidential"])
    _write_card(priv_md_ep, "S1-04", title="MD Priv Task", status="todo")
    _write_card(priv_stream_ep, "S1-05", title="Stream Priv Task", status="todo")
    _write_card(priv_storage_ep, "S1-06", title="Storage Priv Task", status="todo")

    (priv_md_ep / "specs" / "secret-note.md").write_text("# Secret MD-Epic Spec\nTOPSECRET_MD_SPEC\n", encoding="utf-8")
    (priv_stream_ep / "specs" / "stream-note.md").write_text("# Secret Stream Spec\nTOPSECRET_STREAM_SPEC\n", encoding="utf-8")
    (priv_storage_ep / "specs" / "storage-note.md").write_text("# Secret Storage Spec\nTOPSECRET_STORAGE_SPEC\n", encoding="utf-8")
    (pub_ep / "specs" / "public-note.md").write_text("# Public Spec\nPUBLIC_SPEC_OK\n", encoding="utf-8")

    # Board activity: mix of public and private messages, presence, reservations, and archives
    cns_board.record_presence(repo, agent="pub-agent", epic="EPIC_001_PUB", card="S1-01", owns_paths=["src/pub.py"])
    cns_board.record_presence(repo, agent="priv-agent-md", epic="EPIC_002_MDPRIV", card="S1-04", owns_paths=["epics/EPIC_002_MDPRIV/secret.py"])
    cns_board.record_presence(repo, agent="priv-agent-card", epic="EPIC_001_PUB", card="S1-02", owns_paths=["src/hidden.py"])
    cns_board.reserve_paths(repo, agent="priv-agent-md", paths=["epics/EPIC_002_MDPRIV/secret.py"], epic="EPIC_002_MDPRIV")
    cns_board.reserve_paths(repo, agent="pub-agent", paths=["src/pub.py"], epic="EPIC_001_PUB")
    cns_board.post_message(repo, from_agent="pub-agent", to="@all", message="PUBLIC_MSG_ALPHA", epic="EPIC_001_PUB", card="S1-01")
    cns_board.post_message(repo, from_agent="priv-agent-md", to="@all", message="SECRET_MSG_BETA", epic="EPIC_002_MDPRIV", card="S1-04")
    cns_board.post_message(repo, from_agent="priv-agent-card", to="@all", message="SECRET_MSG_GAMMA", epic="EPIC_001_PUB", card="S1-02")

    # Archive mixed general chunk + private epic chunk
    cns_board.archive_board(repo, reason="Mixed session", archived_by="owner", force=True)
    mixed_arc_id = cns_board.list_archives(repo)[0]["id"]

    cns_board.post_message(repo, from_agent="priv-agent-md", to="@all", message="SECRET_ARCHIVE_ONLY", epic="EPIC_002_MDPRIV", card="S1-04")
    cns_board.archive_board(repo, reason="Private epic archive", archived_by="owner", epic="EPIC_002_MDPRIV", force=True)
    priv_arc_id = next(a["id"] for a in cns_board.list_archives(repo) if a.get("epic") == "EPIC_002_MDPRIV")

    # Add fresh active messages after archiving
    cns_board.post_message(repo, from_agent="pub-agent", to="@all", message="PUBLIC_LIVE_MSG", epic="EPIC_001_PUB", card="S1-01")
    cns_board.post_message(repo, from_agent="priv-agent-md", to="@all", message="SECRET_LIVE_MSG", epic="EPIC_002_MDPRIV", card="S1-04")

    # 1) Snapshot check
    snap = streams.collect_repo_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    item_uids = {it["uid"] for it in snap["items"]}
    assert "EPIC_001_PUB/S1-01" in item_uids
    assert "EPIC_001_PUB/S1-02" not in item_uids
    assert "EPIC_001_PUB/S1-03" not in item_uids
    assert "EPIC_002_MDPRIV/S1-04" not in item_uids
    assert "EPIC_003_STRPRIV/S1-05" not in item_uids
    assert "EPIC_004_CUSTPRIV/S1-06" not in item_uids

    board_snap = snap["board"]
    assert all(p.get("agent") == "pub-agent" for p in board_snap["presence"])
    assert all(r.get("agent") == "pub-agent" for r in board_snap["reservations"])
    assert [m.get("message") for m in board_snap["messages"]] == ["PUBLIC_LIVE_MSG"]
    assert all(a.get("epic") != "EPIC_002_MDPRIV" for a in board_snap["archives"])

    # 2) Live server HTTP endpoints with exclude_private=True
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic_mod)
    try:
        st_html, html = _dispatch(srv, "GET", "/")
        assert st_html == 200
        csrf = _extract_csrf_from_html(html)
        hdrs = {"X-SwarmCNS-CSRF": csrf, "Origin": f"http://127.0.0.1:{srv.server_address[1]}"}

        # GET /api/board
        st, board_res = _dispatch(srv, "GET", "/api/board")
        assert st == 200
        assert [m.get("message") for m in board_res["messages"]] == ["PUBLIC_LIVE_MSG"]
        assert all(p.get("agent") == "pub-agent" for p in board_res["presence"])
        assert all(a.get("epic") != "EPIC_002_MDPRIV" for a in board_res["archives"])

        # GET /api/board/search
        st, s_priv = _dispatch(srv, "GET", "/api/board/search?q=SECRET_LIVE_MSG")
        assert st == 200 and s_priv["count"] == 0
        st, s_card = _dispatch(srv, "GET", "/api/board/search?q=SECRET_MSG_GAMMA")
        assert st == 200 and s_card["count"] == 0
        st, s_pub = _dispatch(srv, "GET", "/api/board/search?q=PUBLIC_LIVE_MSG")
        assert st == 200 and s_pub["count"] == 1

        # GET /api/board/archive
        st, arc_list = _dispatch(srv, "GET", "/api/board/archive")
        assert st == 200
        assert all(a["id"] != priv_arc_id for a in arc_list["archives"])
        st, priv_arc_resp = _dispatch(srv, "GET", f"/api/board/archive?id={priv_arc_id}")
        assert st == 403 and priv_arc_resp["error"] == "forbidden_path"
        st, mixed_arc_resp = _dispatch(srv, "GET", f"/api/board/archive?id={mixed_arc_id}")
        assert st == 200
        mixed_texts = [m.get("message") for m in mixed_arc_resp["messages"]]
        assert "PUBLIC_MSG_ALPHA" in mixed_texts
        assert "SECRET_MSG_BETA" not in mixed_texts
        assert "SECRET_MSG_GAMMA" not in mixed_texts

        # GET /api/doc
        for blocked_rel in (
            "epics/EPIC_002_MDPRIV/specs/secret-note.md",
            "private-epics/EPIC_003_STRPRIV/specs/stream-note.md",
            ".eos-local/custom-priv/EPIC_004_CUSTPRIV/specs/storage-note.md",
            "epics/EPIC_001_PUB/_eos/work/S1-02.md",
            "epics/EPIC_001_PUB/_eos/work/S1-03.md",
        ):
            st, doc_res = _dispatch(srv, "GET", f"/api/doc?path={blocked_rel}")
            assert st == 403, f"Expected 403 for {blocked_rel}, got {st}: {doc_res}"
            assert doc_res["error"] == "forbidden_path"

        st, ok_doc = _dispatch(srv, "GET", "/api/doc?path=epics/EPIC_001_PUB/specs/public-note.md")
        assert st == 200 and "PUBLIC_SPEC_OK" in ok_doc["markdown"]

        # Mutating card routes on visibility:private card in public epic -> 403 forbidden_path
        for route, payload in (
            ("/api/card/edit", {"epic_id": "EPIC_001_PUB", "card_id": "S1-02", "title": "Tampered"}),
            ("/api/card/comment", {"epic_id": "EPIC_001_PUB", "card_id": "S1-02", "message": "Leak comment"}),
            ("/api/card/reclaim", {"epic_id": "EPIC_001_PUB", "card_id": "S1-02", "reason": "Force"}),
            ("/api/card/reorder", {"epic_id": "EPIC_001_PUB", "dragged_card_id": "S1-02", "ordered_card_ids": ["S1-02", "S1-01"]}),
            ("/api/action", {"action": "set_priority", "payload": {"epic_id": "EPIC_001_PUB", "card_id": "S1-02", "priority": 9}}),
        ):
            st, mut_res = _dispatch(srv, "POST", route, body_json=payload, headers=hdrs)
            assert st == 403, f"Expected 403 on {route}, got {st}: {mut_res}"
            assert mut_res["error"] == "forbidden_path"

        # Verify S1-02 remained unmutated
        s102_text = (pub_ep / "_eos" / "work" / "S1-02.md").read_text(encoding="utf-8")
        assert "Tampered" not in s102_text
        assert "Leak comment" not in s102_text

        # Public card S1-01 mutation succeeds
        st, ok_comment = _dispatch(
            srv,
            "POST",
            "/api/card/comment",
            body_json={"epic_id": "EPIC_001_PUB", "card_id": "S1-01", "message": "Public ok"},
            headers=hdrs,
        )
        assert st == 200 and ok_comment["ok"] is True

        # Local grounded chat respects exclude_private
        chat_res = cns_control._local_grounded_chat(
            snap,
            "find SECRET_LIVE_MSG",
            writable=False,
            board_hits=cns_board.search_messages(repo, "SECRET_LIVE_MSG", include_archive=True, limit=8),
            repo_root=repo,
        )
        assert "SECRET_LIVE_MSG" not in chat_res["reply"]
    finally:
        srv.server_close()


def test_epic_ingest_cache_ev_sig_and_stale_evidence_policy(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "ingest_ev")
    ep = _create_epic(repo, "EPIC_001_EVC")
    (repo / ".eos-local").mkdir(exist_ok=True)
    (repo / ".eos-local" / "privacy_policy.yaml").write_text(
        yaml.safe_dump({"force_private_tags": ["internal-only"]}, sort_keys=False),
        encoding="utf-8",
    )
    spec_file = ep / "specs" / "spec-a.md"
    spec_file.write_text("v1 spec\n", encoding="utf-8")
    ev_hash = epic_mod.hash_evidence_target(spec_file)
    _write_card(
        ep,
        "S1-01",
        status="done",
        evidence=["file:spec-a.md (pass)#sec"],
        evidence_hashes={"spec-a.md": ev_hash},
    )
    _write_card(
        ep,
        "S1-02",
        status="done",
        tags=["internal-only"],
        evidence=["missing-priv.md"],
    )

    snap1 = streams.collect_repo_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    assert snap1["audit"]["stale_evidence"] == []
    assert [it["id"] for it in snap1["items"]] == ["S1-01"]

    # Modify specs/spec-a.md (with different size/mtime) -> _EPIC_INGEST_CACHE MUST invalidate!
    spec_file.write_text("v2 modified spec with different length\n", encoding="utf-8")
    snap2 = streams.collect_repo_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    stale_uids = [s["uid"] for s in snap2["audit"]["stale_evidence"]]
    assert "EPIC_001_EVC/S1-01" in stale_uids

    # scan_repo_stale_evidence also routes through card_matches_private_policy
    stale_scan = streams.scan_repo_stale_evidence(repo, exclude_private=True, epic_mod=epic_mod)
    assert [s["uid"] for s in stale_scan] == ["EPIC_001_EVC/S1-01"]


def test_multi_repo_query_param_consistency_and_worktree_resolve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_a = _init_git_repo(tmp_path, "repo-a")
    repo_b = _init_git_repo(tmp_path, "repo-b")
    ep_a = _create_epic(repo_a, "EPIC_001_AAA")
    ep_b = _create_epic(repo_b, "EPIC_001_BBB")
    _write_card(ep_a, "S1-01", title="Alpha Card")
    _write_card(ep_b, "S1-01", title="Beta Card")

    # Worktree path resolution under exclude_private=True
    wt_real = (tmp_path / "wt_priv_real").resolve()
    wt_real.mkdir()
    wt_link = tmp_path / "wt_priv_link"
    try:
        wt_link.symlink_to(wt_real)
    except OSError:
        wt_link = wt_real
    _write_card(ep_a, "S1-02", title="Priv WT Card", visibility="private", worktree=str(wt_link), branch="priv/wt-branch")

    import cns_worktree

    monkeypatch.setattr(
        cns_worktree,
        "discover_worktrees",
        lambda _root, target_branch=None: [
            {
                "path": str(repo_a),
                "branch": "main",
                "is_primary": True,
                "is_linked": False,
                "bare": False,
                "is_dirty": False,
                "locked": False,
                "active_git_op": None,
                "dirty_files": 0,
                "prunable": False,
                "exists": True,
                "provider": "eos",
                "head_sha": "0" * 40,
                "merge_status": "primary",
                "ahead": 0,
                "behind": 0,
            },
            {
                "path": str(wt_real),
                "branch": "other-branch",
                "is_primary": False,
                "is_linked": True,
                "bare": False,
                "is_dirty": False,
                "locked": False,
                "active_git_op": None,
                "dirty_files": 0,
                "prunable": False,
                "exists": True,
                "provider": "eos",
                "head_sha": "0" * 40,
                "merge_status": "clean_merged",
                "ahead": 0,
                "behind": 0,
            },
        ],
    )
    monkeypatch.setattr(
        cns_worktree,
        "verify_branch_merged",
        lambda *_a, **_kw: {"merged": True, "method": "mock"},
    )

    srv = cns_site.create_live_server(
        repo_a,
        repos=[repo_a, repo_b],
        host="127.0.0.1",
        port=0,
        writable=True,
        exclude_private=True,
        epic_mod=epic_mod,
    )
    try:
        # Unknown ?repo= returns 404 unknown_repo on GET & POST instead of hitting primary_ctx
        st, err_get = _dispatch(srv, "GET", "/api/snapshot.json?repo=nonexistent")
        assert st == 404 and err_get["error"] == "unknown_repo"

        st, ok_b = _dispatch(srv, "GET", "/api/snapshot.json?repo=repo-b")
        assert st == 200 and ok_b["meta"]["repo_id"] == "repo-b"
        assert [e["id"] for e in ok_b["epics"]] == ["EPIC_001_BBB"]

        # POST ?repo=nonexistent -> 404 unknown_repo
        st, err_post = _dispatch(srv, "POST", "/api/card/edit?repo=nonexistent", body_json={})
        assert st == 404 and err_post["error"] == "unknown_repo"

        # POST ?repo=repo-b edits repo-b cleanly using repo-b CSRF token
        _, html_b = _dispatch(srv, "GET", "/?repo=repo-b")
        csrf_b = _extract_csrf_from_html(html_b)
        hdrs_b = {"X-SwarmCNS-CSRF": csrf_b, "Origin": f"http://127.0.0.1:{srv.server_address[1]}"}
        st, edit_b = _dispatch(
            srv,
            "POST",
            "/api/card/edit?repo=repo-b",
            body_json={"epic_id": "EPIC_001_BBB", "card_id": "S1-01", "title": "Beta Edited"},
            headers=hdrs_b,
        )
        assert st == 200 and edit_b["ok"] is True
        assert "Beta Edited" in (ep_b / "_eos" / "work" / "S1-01.md").read_text(encoding="utf-8")
        assert "Beta Edited" not in (ep_a / "_eos" / "work" / "S1-01.md").read_text(encoding="utf-8")

        # GET /api/worktrees masks resolved symlinked private worktree
        st, wt_res = _dispatch(srv, "GET", "/api/worktrees")
        assert st == 200
        linked_wt = [w for w in wt_res["worktrees"] if not w.get("is_primary")]
        assert linked_wt and linked_wt[0]["path"] == "[private-worktree]"
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# 2. Frontend JS & cns-widget.js Tests (Node VM)
# ---------------------------------------------------------------------------


def test_app_js_caches_embed_hardening_css_escape_and_rtl() -> None:
    script = r'''
const assert = require("assert");

// Minimal DOM & window stub so _applyControlResponse / refreshSnapshot can run in Node
function makeEl() {
  return {
    textContent: "",
    innerHTML: "",
    hidden: false,
    open: false,
    className: "",
    style: {},
    dataset: {},
    children: [],
    classList: { add() {}, remove() {}, toggle() {} },
    setAttribute() {},
    getAttribute() { return ""; },
    appendChild(c) { this.children.push(c); },
    remove() {},
    addEventListener() {},
    querySelector(sel) { return sel === ".toast-close-btn" ? makeEl() : null; },
    querySelectorAll() { return []; },
  };
}
const elsById = new Map();
global.document = {
  hidden: false,
  documentElement: { dir: "rtl", style: {}, setAttribute() {} },
  head: { appendChild() {} },
  body: makeEl(),
  getElementById(id) {
    if (!elsById.has(id)) elsById.set(id, makeEl());
    return elsById.get(id);
  },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement() { return makeEl(); },
  addEventListener() {},
};
global.HTMLDialogElement = { prototype: { closedBy: true } };
let nextBoardHash = "bh-1";
global.fetch = async (url) => ({
  ok: true,
  status: 200,
  headers: { get: () => "" },
  json: async () => ({
    meta: { snapshot_hash: "sh-1", repo_id: "repo-a", counts: {} },
    epics: [],
    items: [],
    streams: [],
    board: { board_hash: nextBoardHash },
    audit: {},
    progress_map: { nodes: [], edges: [] },
    dag: { nodes: [], edges: [] },
    knowledge: { nodes: [], edges: [] },
  }),
});
global.window = {
  __EOS_LIVE_API__: "/api/snapshot.json",
  __EOS_RUNTIME__: {
    live_api: "/api/snapshot.json",
    doc_api: "/api/doc",
    writable: true,
  },
  location: { hash: "", pathname: "/", search: "" },
  addEventListener() {},
  localStorage: { getItem() { return null; }, setItem() {} },
  matchMedia() { return { matches: false, addEventListener() {} }; },
};
global.localStorage = global.window.localStorage;

const app = require("./framework/site_assets/app.js");

// 1. sanitizeEmbedBaseUrl allowlist
assert.strictEqual(app.sanitizeEmbedBaseUrl("https://status.example.org/eos/"), "https://status.example.org/eos");
assert.strictEqual(app.sanitizeEmbedBaseUrl("http://localhost:8765"), "http://localhost:8765");
assert.strictEqual(app.sanitizeEmbedBaseUrl("javascript:alert(1)"), "https://example.org/eos-public");
assert.strictEqual(app.sanitizeEmbedBaseUrl("ftp://example.org/eos"), "https://example.org/eos-public");
assert.strictEqual(app.sanitizeEmbedBaseUrl("https://user:pass@example.org"), "https://example.org/eos-public");

// 2. buildEmbedSnippets escapes '&' and quotes in iframeSrc
const snips = app.buildEmbedSnippets({
  mode: "subway",
  color: "status",
  theme: "dark",
  baseUrl: "https://example.org/eos'\"&x",
  applyUrl: "https://example.org/apply?a=1&b=2",
});
assert(!snips.iframeHtml.includes("https://example.org/eos'\"&x/embed.html"), "Raw unescaped quote/& leaked into iframeHtml");
assert(snips.iframeHtml.includes("&amp;"), "Expected &amp; entity escaping in iframe src attribute");

// 3. _applyControlResponse and refreshSnapshot (board_hash change) invalidate worktreesRepo / finopsRepo / errors
app.state.worktreesRepo = "repo-a";
app.state.worktreesError = "stale err";
app.state.finopsRepo = "repo-a|all";
app.state.finopsError = "stale err";
(async () => {
  await app._applyControlResponse({ snapshot: { meta: { snapshot_hash: "sh-1", repo_id: "repo-a", counts: {} }, epics: [], items: [], streams: [], board: { board_hash: "bh-1" }, audit: {}, progress_map: { nodes: [], edges: [] }, dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] } }, result: { message: "ok" } });
  assert.strictEqual(app.state.worktreesRepo, null);
  assert.strictEqual(app.state.worktreesError, "");
  assert.strictEqual(app.state.finopsRepo, null);
  assert.strictEqual(app.state.finopsError, "");

  app.state.worktreesRepo = "repo-a";
  app.state.worktreesError = "err-2";
  app.state.finopsRepo = "repo-a|all";
  app.state.finopsError = "err-2";
  nextBoardHash = "bh-2";
  await app.refreshSnapshot(false);
  assert.strictEqual(app.state.worktreesRepo, null);
  assert.strictEqual(app.state.worktreesError, "");
  assert.strictEqual(app.state.finopsRepo, null);
  assert.strictEqual(app.state.finopsError, "");
    console.log("APP_JS_PART1_OK");
    process.exit(0);
  })().catch((err) => {
    console.error(err);
    process.exit(1);
  });
'''
    out = _run_node(script)
    assert "APP_JS_PART1_OK" in out

    # Verify RTL Kanban resize drag direction, Progress Map CSS.escape on epic_id, docCache cap/clear, and cns-widget.js RTL Gantt
    app_src = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    assert 'document.documentElement.dir === "rtl" ? -1 : 1' in app_src
    assert 'if (force) docCache.clear();' in app_src
    assert 'DOC_CACHE_MAX = 64' in app_src
    assert '[data-pm-epic="${safeEpicAttr}"]' in app_src

    widget_src = (ASSETS_DIR / "cns-widget.js").read_text(encoding="utf-8")
    assert ".eos-shell[dir='rtl'] .eos-gantt-track { direction: ltr; }" in widget_src


def test_app_js_doc_cache_limit_and_refresh_clear() -> None:
    script = r'''
const assert = require("assert");
global.window = {
  __EOS_LIVE_API__: "/api/snapshot.json",
  __EOS_RUNTIME__: { live_api: "/api/snapshot.json", doc_api: "/api/doc" },
};
global.fetch = async (url) => ({
  ok: true,
  status: 200,
  headers: { get: () => "" },
  json: async () => ({ ok: true, markdown: "# Doc " + url }),
});
const app = require("./framework/site_assets/app.js");
app.setTestSnapshot({ meta: { snapshot_hash: "h1", repo_id: "r1", counts: {} }, epics: [], items: [], streams: [], board: {}, audit: {}, progress_map: { nodes: [], edges: [] }, dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] } });
(async () => {
  for (let i = 0; i < 80; i++) {
    await app.loadDocMarkdown({ path: `docs/f_${i}.md` });
  }
  assert.strictEqual(app.docCache.size, 64, "docCache must be capped at 64 entries");
  await app.refreshSnapshot(true);
  assert.strictEqual(app.docCache.size, 0, "refreshSnapshot(true) must clear docCache");
  console.log("DOC_CACHE_OK");
})();
'''
    out = _run_node(script)
    assert "DOC_CACHE_OK" in out


# ---------------------------------------------------------------------------
# 3. cns_init.py GitHub Remote Parsing
# ---------------------------------------------------------------------------


def test_cns_init_github_remote_url_variants(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "init_urls")

    # No remote -> placeholder
    assert "<owner>/<repo>" in cns_init.build_verified_badge_snippet(repo)

    cases = [
        ("ssh://git@github.com:443/acme/widget.git", "acme/widget"),
        ("https://x-access-token@github.com/acme/widget.git", "acme/widget"),
        ("https://user:pass@github.com:8443/acme/widget", "acme/widget"),
        ("git@github.com:/acme/widget.git", "acme/widget"),
        ("git@github.com:acme/widget.git", "acme/widget"),
        ("https://evil-github.com/acme/widget.git", "<owner>/<repo>"),
        ("https://github.com.evil.com/acme/widget.git", "<owner>/<repo>"),
        ("https://gitlab.com/group/sub/widget.git", "<owner>/<repo>"),
    ]
    _git(repo, "remote", "add", "origin", "https://github.com/init/init.git")
    for remote_url, expected in cases:
        _git(repo, "remote", "set-url", "origin", remote_url)
        badge = cns_init.build_verified_badge_snippet(repo)
        assert f"https://github.com/{expected}/actions/workflows/cns-pr-proof.yml/badge.svg" in badge


# ---------------------------------------------------------------------------
# 4. cns_top.py C1 Unterminated, CSI Drain, Watch Files, Overlay Clipping
# ---------------------------------------------------------------------------


def test_cns_top_c1_csi_drain_watch_files_and_overlay_clip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Unterminated C1 OSC & DCS/PM/APC/SOS payloads stripped
    assert cns_top.sanitize_terminal_text("ok\x9d0;spoofed-title") == "ok"
    assert cns_top.sanitize_terminal_text("ok\x901$qPAYLOAD") == "ok"
    assert cns_top.sanitize_terminal_text("ok\x9fAPC_UNTERMINATED") == "ok"
    # Isolated \x9f before BiDi still preserves trailing safe text
    assert cns_top.sanitize_terminal_text("\x9f\u202ereversed\u202c") == "reversed"

    # Multi-byte CSI drain in _read_vt100_key_posix
    fake_stream = io.StringIO("\x1b[1;5A")
    monkeypatch.setattr(cns_top.sys, "stdin", fake_stream)
    monkeypatch.setattr(cns_top.select, "select", lambda rlist, *_a: (rlist if fake_stream.tell() < len(fake_stream.getvalue()) else [], [], []))
    key = cns_top._read_vt100_key_posix(0.1)
    assert key == "ESC"
    assert fake_stream.read() == "", "Trailing CSI bytes were left in stdin"

    fake_up = io.StringIO("\x1b[A")
    monkeypatch.setattr(cns_top.sys, "stdin", fake_up)
    monkeypatch.setattr(cns_top.select, "select", lambda rlist, *_a: (rlist if fake_up.tell() < len(fake_up.getvalue()) else [], [], []))
    assert cns_top._read_vt100_key_posix(0.1) == "UP"

    # Stat signature watches framework/cns_repo_config.yaml and streams.yaml
    repo = _init_git_repo(tmp_path, "top_stat")
    ep = _create_epic(repo, "EPIC_001_TOP")
    fw_cfg = repo / "framework" / "cns_repo_config.yaml"
    fw_cfg.parent.mkdir(parents=True, exist_ok=True)
    fw_cfg.write_text("repo_id: top_stat\n", encoding="utf-8")
    streams_y = repo / "streams.yaml"
    streams_y.write_text("streams: []\n", encoding="utf-8")

    sig1 = cns_top._compute_top_stat_signature(repo, [ep])
    fw_cfg.write_text("repo_id: top_stat_v2_longer\n", encoding="utf-8")
    sig2 = cns_top._compute_top_stat_signature(repo, [ep])
    assert sig1 != sig2

    streams_y.write_text("streams:\n  - id: extra\n", encoding="utf-8")
    sig3 = cns_top._compute_top_stat_signature(repo, [ep])
    assert sig2 != sig3


# ---------------------------------------------------------------------------
# 5. cns_replay.py Newest 2000 Lines & Ambiguous Short Card ID
# ---------------------------------------------------------------------------


def test_cns_replay_newest_telemetry_and_ambiguous_short_card_id(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "replay_sec")
    pub_ep = _create_epic(repo, "EPIC_001_PUB")
    priv_ep = _create_epic(repo, "EPIC_002_PRIV", rel_parent="private-epics", private_epic_md=True)
    (repo / ".eos-local").mkdir(exist_ok=True)
    (repo / ".eos-local" / "cns_local_streams.yaml").write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "priv-stream",
                        "kind": "epics_dir",
                        "path": "private-epics",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    _write_card(pub_ep, "S1-01", title="Public S1-01", status="done")
    _write_card(priv_ep, "S1-01", title="Private S1-01", status="done")

    # Commit referencing un-epiced ambiguous short card ID S1-01
    (repo / "ambig.txt").write_text("touch\n", encoding="utf-8")
    _git(repo, "add", "ambig.txt")
    _git(repo, "commit", "-m", "S1-01: secret ambiguous work")

    # Write >2000 lines to messages.jsonl with a board_pause event at the very end
    bdir = cns_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps({"id": f"m-{i}", "ts": "2026-12-08T00:00:00Z", "kind": "note", "from_agent": "a", "to": "@all", "message": "noise"})
        for i in range(2050)
    ]
    lines.append(
        json.dumps({"id": "m-last", "ts": "2026-12-08T12:00:00Z", "kind": "note", "event_type": "board_pause", "from_agent": "owner", "to": "@all", "message": "Metaswarm paused at tail"})
    )
    (bdir / "messages.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    payload = cns_replay.compile_replay_bundle(repo)
    assert payload["summary"]["board_pauses"] >= 1
    commit_events = [ev for ev in payload["events"] if ev["kind"] == "git_commit"]
    assert all("secret ambiguous work" not in (ev.get("summary") or "") for ev in commit_events)


# ---------------------------------------------------------------------------
# 6. cns_finops.py + cns_finops_parsers.py cache_write_per_1m
# ---------------------------------------------------------------------------


def test_finops_cache_write_per_1m_and_claude_fallback(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "finops_cw")
    ep = _create_epic(repo, "EPIC_001_FIN")
    _write_card(ep, "S1-01", title="Claude Cache Write Card", status="done", evidence=["pytest"])

    # 1) Default 1.25x fallback for Claude cache_creation_tokens when cache_write_per_1m omitted
    fresh_ep = cns_finops._parse_iso_epoch(cns_finops.DEFAULT_PRICING_EFFECTIVE_DATE) or time.time()
    est_def = cns_finops.estimate_event_cost(
        repo,
        model="claude-sonnet-4-5",
        tool="claude",
        input_tokens=0,
        output_tokens=0,
        cache_read_tokens=0,
        cache_creation_tokens=1_000_000,
        now_epoch=fresh_ep + 86400.0,
    )
    # claude-sonnet-4-5 input_per_1m=3.0 -> 1.25x = 3.75
    assert est_def["cost_usd"] == pytest.approx(3.75)

    # 2) Explicit cache_write_per_1m in .eos-local/pricing.json overrides 1.25x
    pricing_p = cns_finops.local_pricing_path(repo)
    pricing_p.parent.mkdir(parents=True, exist_ok=True)
    pricing_p.write_text(
        json.dumps(
            {
                "effective_date": "2026-12-08",
                "models": {
                    "claude-sonnet-4-5": {
                        "input_per_1m": 4.0,
                        "output_per_1m": 20.0,
                        "cache_read_per_1m": 0.4,
                        "cache_write_per_1m": 6.0,
                        "billing_mode": "api",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    claude_root = tmp_path / "claude_logs"
    log_file = claude_root / "proj" / "session.jsonl"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.write_text(
        json.dumps(
            {
                "type": "assistant",
                "sessionId": "sess-cw-1",
                "timestamp": "2026-12-08T16:00:00Z",
                "message": {
                    "model": "claude-sonnet-4-5",
                    "usage": {
                        "input_tokens": 500_000,
                        "output_tokens": 0,
                        "cache_read_input_tokens": 0,
                        "cache_creation_input_tokens": 500_000,
                    },
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    ing = cns_finops_parsers.ingest_local_sessions(
        repo,
        tools=("claude",),
        search_roots={"claude": claude_root},
        now_epoch=fresh_ep + 86400.0,
    )
    assert ing["ingested_events"] == 1
    import cns_device

    ledger = cns_device.load_usage_ledger(repo)
    assert len(ledger["events"]) == 1
    # 0.5M * $4.0 + 0.5M * $6.0 = $2.0 + $3.0 = $5.0
    assert ledger["events"][0]["cost_usd"] == pytest.approx(5.0)
