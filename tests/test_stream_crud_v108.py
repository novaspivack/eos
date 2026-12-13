"""Comprehensive tests for S2-02: Custom Stream Create, Safe Delete & Card Reassignment API."""

from __future__ import annotations

import http.client
import io
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic
import cns_config
import cns_site
import streams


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


def _make_repo(tmp_path: Path, *, auto_discover_only: bool = False, multi_user: bool = False) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    (repo / ".gitignore").write_text(".cns-local/\n.eos-local/\neos/cns_local_streams.yaml\n", encoding="utf-8")
    (repo / "eos").mkdir()

    ep1_dir = repo / "specs" / "EPIC_001_ALP"
    epic.init_epic(ep1_dir, "EPIC_001_ALP", "Alpha Core", light=False, scope="Core product work.")
    ep1 = epic.load_epic(ep1_dir)
    epic.new_card(
        ep1, "S1-01", "Existing Alpha Task", "S1", None, "backend", None, None,
        [], [], [], [], "Existing card in target epic.", status="todo",
    )
    epic.render_epic(ep1)

    (repo / "notes").mkdir()
    (repo / "notes" / "WATCHLIST.md").write_text(
        "# Watchlist\n\n| Item | Category | Verdict |\n| --- | --- | --- |\n| Ruff | lint | adopt |\n",
        encoding="utf-8",
    )

    extra_cfg = ""
    if multi_user:
        extra_cfg += (
            "team:\n"
            "  mode: multi_user\n"
            "  members:\n"
            "    - uid: usr_alice\n"
            "      handle: alice\n"
            "      role: leader\n"
        )
        (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
        (repo / ".eos-local" / "identity.json").write_text(
            json.dumps({"uid": "usr_alice", "handle": "alice", "role": "leader"}),
            encoding="utf-8",
        )

    streams_block = ""
    if not auto_discover_only:
        streams_block = (
            "streams:\n"
            "  - id: epics\n"
            "    title: Epics\n"
            "    kind: epics_dir\n"
            "    category: epics\n"
            "    path: specs\n"
            "  - id: watchlist\n"
            "    title: Watchlist\n"
            "    kind: markdown_table\n"
            "    category: watchlist\n"
            "    path: notes/WATCHLIST.md\n"
        )

    cfg_path = repo / "eos" / "cns_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: stream-crud-demo\n"
        "approval_authority: Project Owner\n"
        "custom_preserved_key: keep-me-intact\n"
        "worktree:\n"
        "  enabled: false\n"
        "validate:\n"
        "  worktree_check: false\n"
        "brief:\n"
        "  footer_template: portable\n"
        + extra_cfg
        + streams_block,
        encoding="utf-8",
    )
    return repo, cfg_path


def test_stream_classification_builtin_vs_custom_and_deletable_projection(tmp_path: Path) -> None:
    repo, cfg_path = _make_repo(tmp_path)
    # Even if someone marks a BUILTIN_STREAM_IDS entry with custom: true in YAML, deletable must stay False.
    cfg_text = cfg_path.read_text(encoding="utf-8") + "  - id: ideas\n    title: Ideas\n    kind: epics_dir\n    path: specs\n    custom: true\n"
    cfg_path.write_text(cfg_text, encoding="utf-8")

    streams.clear_caches()
    snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, lite=True)
    by_id = {s["id"]: s for s in snap["streams"]}

    assert by_id["epics"]["custom"] is False
    assert by_id["epics"]["private"] is False
    assert by_id["epics"]["deletable"] is False

    assert by_id["watchlist"]["custom"] is False
    assert by_id["watchlist"]["deletable"] is False

    assert by_id["ideas"]["custom"] is True
    assert by_id["ideas"]["deletable"] is False


def test_stream_crud_security_and_validation_gates(tmp_path: Path) -> None:
    repo, cfg_path = _make_repo(tmp_path, multi_user=True)

    # 1. Read-only server refuses both create & delete with 405
    ro_srv = cns_site.create_live_server(repo, port=0, config_path=cfg_path, writable=False, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": ro_srv.cns_csrf_token}
        for route, payload in (
            ("/api/stream/create", {"title": "New Stream"}),
            ("/api/stream/delete", {"stream_id": "epics", "confirm": True}),
        ):
            st, data = _dispatch(ro_srv, "POST", route, body=payload, headers=hdrs)
            assert st == 405
            assert data["error"] == "read_only_server"
    finally:
        ro_srv.server_close()

    # 2. Writable server security gates (Host, Origin, CSRF, multi_user actor, validation)
    srv = cns_site.create_live_server(repo, port=0, config_path=cfg_path, writable=True, epic_mod=epic)
    try:
        tok = srv.cns_csrf_token
        good_hdrs = {"X-SwarmCNS-CSRF": tok}

        # Bad Host -> 403
        st, data = _dispatch(srv, "POST", "/api/stream/create", body={"title": "Research"}, headers=good_hdrs, host="evil.example")
        assert st == 403 and data["error"] == "invalid_host"

        # Cross-origin -> 403
        st, data = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Research"},
            headers={**good_hdrs, "Origin": "https://evil.example"},
        )
        assert st == 403 and data["error"] == "invalid_origin"

        # Missing / mismatched CSRF -> 403
        for route, payload in (
            ("/api/stream/create", {"title": "Research"}),
            ("/api/stream/delete", {"stream_id": "epics", "confirm": True}),
        ):
            st, data = _dispatch(srv, "POST", route, body=payload, headers={"X-SwarmCNS-CSRF": "bad-token"})
            assert st == 403 and data["error"] == "invalid_csrf"

        # multi_user actor mismatch -> 403 actor_mismatch
        st, data = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Research", "by": "mallory"},
            headers=good_hdrs,
        )
        assert st == 403 and data["reason"] == "actor_mismatch"

        # Invalid slug / path traversal rejection -> 400
        for bad_id in ("../escape", "bad/slug", "UPPER", "a", "1bad", "has space"):
            st, data = _dispatch(
                srv,
                "POST",
                "/api/stream/create",
                body={"title": "Test", "id": bad_id, "by": "alice"},
                headers=good_hdrs,
            )
            assert st == 400 and data["error"] == "invalid_stream_id"

        # Invalid color -> 400
        for bad_color in ("red", "#12345", "#gggggg", "2563eb"):
            st, data = _dispatch(
                srv,
                "POST",
                "/api/stream/create",
                body={"title": "Valid Name", "color": bad_color, "by": "alice"},
                headers=good_hdrs,
            )
            assert st == 400 and data["error"] == "invalid_color"

        # Built-in ID collision on create -> 409
        for reserved_id in ("epics", "crm", "ideas", "watchlist", "notes", "advisory", "marketing", "knowledge"):
            st, data = _dispatch(
                srv,
                "POST",
                "/api/stream/create",
                body={"title": "Collision", "id": reserved_id, "by": "alice"},
                headers=good_hdrs,
            )
            assert st == 409 and data["error"] == "stream_id_conflict"

        # Built-in stream delete protection -> 403 builtin_stream_protected
        for builtin_id in ("epics", "watchlist", "crm", "ideas"):
            st, data = _dispatch(
                srv,
                "POST",
                "/api/stream/delete",
                body={"stream_id": builtin_id, "confirm": True, "by": "alice"},
                headers=good_hdrs,
            )
            assert st == 403 and data["error"] == "builtin_stream_protected"

        # Unknown stream delete -> 404
        st, data = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={"stream_id": "nonexistent", "confirm": True, "by": "alice"},
            headers=good_hdrs,
        )
        assert st == 404 and data["error"] == "stream_not_found"

        # Create custom stream then test missing confirm: true and duplicate slug 409
        st, data = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Research Lab", "by": "alice"},
            headers=good_hdrs,
        )
        assert st == 200, data
        assert data["stream"]["id"] == "research-lab"
        assert data["stream"]["deletable"] is True

        # Duplicate slug -> 409
        st, dup_data = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Research Lab", "by": "alice"},
            headers=good_hdrs,
        )
        assert st == 409 and dup_data["error"] == "stream_id_conflict"

        # Missing confirm: true -> 400
        st, no_conf = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={"stream_id": "research-lab", "by": "alice"},
            headers=good_hdrs,
        )
        assert st == 400 and no_conf["error"] == "confirmation_required"
    finally:
        srv.server_close()


def test_create_shared_and_private_streams_no_leak_and_quick_add(tmp_path: Path) -> None:
    # Use auto-discovery mode (no streams: list initially in cns_repo_config.yaml)
    repo, cfg_path = _make_repo(tmp_path, auto_discover_only=True)
    srv = cns_site.create_live_server(repo, port=0, config_path=cfg_path, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # 1. Create shared custom stream (auto-slugified id, explicit color)
        st, shared_res = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={
                "title": "Partner Ops",
                "color": "#14B8A6",
                "description": "Partner integrations and reviews.",
                "private": False,
            },
            headers=hdrs,
        )
        assert st == 200, shared_res
        assert shared_res["ok"] is True
        shared_stream = shared_res["stream"]
        assert shared_stream["id"] == "partner-ops"
        assert shared_stream["custom"] is True
        assert shared_stream["private"] is False
        assert shared_stream["deletable"] is True
        assert shared_stream["color"] == "#14b8a6"
        assert shared_stream["path"].startswith("specs/STREAMS/partner-ops/EPIC_001_")
        assert shared_res["snapshot_hash"]
        assert (repo / shared_stream["path"] / "_cns" / "EPIC.md").is_file()

        # Verify existing YAML keys were preserved cleanly
        loaded_shared_yaml = cns_config.yaml_safe_load(cfg_path.read_text(encoding="utf-8"))
        assert loaded_shared_yaml["custom_preserved_key"] == "keep-me-intact"
        assert loaded_shared_yaml["repo_id"] == "stream-crud-demo"

        # 2. Create private custom stream
        st, priv_res = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={
                "title": "Founder Scratchpad",
                "id": "founder_scratch",
                "private": True,
            },
            headers=hdrs,
        )
        assert st == 200, priv_res
        priv_stream = priv_res["stream"]
        assert priv_stream["id"] == "founder_scratch"
        assert priv_stream["custom"] is True
        assert priv_stream["private"] is True
        assert priv_stream["deletable"] is True
        assert priv_stream["path"].startswith(".cns-local/streams/founder_scratch/EPIC_001_")
        assert (repo / priv_stream["path"] / "_cns" / "EPIC.md").is_file()
        assert (repo / "eos" / "cns_local_streams.yaml").is_file()

        # 3. Verify neither custom stream leaked into default 'epics' stream
        streams.clear_caches()
        snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, lite=True)
        epics_by_stream: dict[str, list[str]] = {}
        for ep_rec in snap["epics"]:
            epics_by_stream.setdefault(ep_rec["stream_id"], []).append(ep_rec["id"])
        assert epics_by_stream["epics"] == ["EPIC_001_ALP"]
        assert epics_by_stream["partner-ops"] == [shared_res["epic_id"]]
        assert epics_by_stream["founder_scratch"] == [priv_res["epic_id"]]

        # Verify exclude_private=True omits private stream and does not leak it into 'epics'
        pub_snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, exclude_private=True, epic_mod=epic, lite=True)
        pub_stream_ids = {s["id"] for s in pub_snap["streams"]}
        assert "partner-ops" in pub_stream_ids
        assert "founder_scratch" not in pub_stream_ids
        assert [e["id"] for e in pub_snap["epics"] if e["stream_id"] == "epics"] == ["EPIC_001_ALP"]

        # 4. Verify + Quick Add works immediately against both new custom streams
        st, qa_shared = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={
                "epic_id": shared_res["epic_id"],
                "title": "Onboard Launch Partner",
                "stage": "S1",
            },
            headers=hdrs,
        )
        assert st == 200, qa_shared
        assert qa_shared["result"]["card_id"] == "S1-01"
        assert any(
            it["stream_id"] == "partner-ops" and it["id"] == "S1-01" and it["title"] == "Onboard Launch Partner"
            for it in qa_shared["snapshot"]["items"]
        )

        st, qa_priv = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={
                "epic_id": priv_res["epic_id"],
                "title": "Private Thought",
                "stage": "S1",
            },
            headers=hdrs,
        )
        assert st == 200, qa_priv
        assert qa_priv["result"]["card_id"] == "S1-01"
        assert any(
            it["stream_id"] == "founder_scratch" and it["id"] == "S1-01"
            for it in qa_priv["snapshot"]["items"]
        )
    finally:
        srv.server_close()


def test_delete_empty_custom_stream_clean_vs_user_files_preserved(tmp_path: Path) -> None:
    repo, cfg_path = _make_repo(tmp_path)
    srv = cns_site.create_live_server(repo, port=0, config_path=cfg_path, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # Empty stream A: clean scaffold -> removed completely
        st, res_a = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Empty Clean", "id": "empty-clean"},
            headers=hdrs,
        )
        assert st == 200
        ep_a_dir = repo / res_a["stream"]["path"]
        assert ep_a_dir.is_dir()

        st, del_a = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={"stream_id": "empty-clean", "confirm": True},
            headers=hdrs,
        )
        assert st == 200, del_a
        assert del_a["files_preserved"] is False
        assert not ep_a_dir.exists()
        assert not (repo / "specs" / "STREAMS" / "empty-clean").exists()
        assert "empty-clean" not in {s["id"] for s in del_a["snapshot"]["streams"]}

        # Empty stream B: has extra user file -> config removed, files preserved
        st, res_b = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Empty With Notes", "id": "empty-notes"},
            headers=hdrs,
        )
        assert st == 200
        ep_b_dir = repo / res_b["stream"]["path"]
        user_doc = ep_b_dir / "USER_DESIGN.md"
        user_doc.write_text("# Important user notes\n", encoding="utf-8")

        st, del_b = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={"stream_id": "empty-notes", "confirm": True},
            headers=hdrs,
        )
        assert st == 200, del_b
        assert del_b["files_preserved"] is True
        assert user_doc.is_file()
        assert "empty-notes" not in {s["id"] for s in del_b["snapshot"]["streams"]}
        # Ensure preserved folder did not leak into default 'epics' stream
        assert all(e["stream_id"] == "epics" and e["id"] == "EPIC_001_ALP" for e in del_b["snapshot"]["epics"])
    finally:
        srv.server_close()


def test_delete_nonempty_stream_reassign_collision_and_claimed_guard(tmp_path: Path) -> None:
    repo, cfg_path = _make_repo(tmp_path)
    srv = cns_site.create_live_server(repo, port=0, config_path=cfg_path, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # Create custom stream and add two cards (S1-01 collides with target EPIC_001_ALP/S1-01, and S1-02 depends_on S1-01)
        st, cr = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Design Sprint", "id": "design-sprint"},
            headers=hdrs,
        )
        assert st == 200
        src_epic_id = cr["epic_id"]
        src_ep_dir = repo / cr["stream"]["path"]

        st, qa1 = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={"epic_id": src_epic_id, "title": "Wireframe Flow", "stage": "S1"},
            headers=hdrs,
        )
        assert st == 200 and qa1["result"]["card_id"] == "S1-01"

        st, qa2 = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={"epic_id": src_epic_id, "title": "Prototype Review", "stage": "S1", "depends_on": ["S1-01"]},
            headers=hdrs,
        )
        assert st == 200 and qa2["result"]["card_id"] == "S1-02"

        # 1. Non-empty delete without card_action -> 400
        st, no_act = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={"stream_id": "design-sprint", "confirm": True},
            headers=hdrs,
        )
        assert st == 400 and no_act["error"] == "card_action_required"
        assert no_act["card_count"] == 2

        # 2. Mark S1-01 as in_progress / claimed -> 409 refusal
        src_ep = epic.load_epic(src_ep_dir)
        epic.claim_card(src_ep, "S1-01", agent="worker-design", ack_precedence="test claim guard")
        st, claimed_err = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={
                "stream_id": "design-sprint",
                "confirm": True,
                "card_action": "reassign",
                "target_stream_id": "epics",
            },
            headers=hdrs,
        )
        assert st == 409 and claimed_err["error"] == "stream_has_active_cards"
        assert claimed_err["card_id"] == "S1-01"
        # Ensure stream & cards are untouched after 409
        assert (src_ep_dir / "_cns" / "work" / "S1-01.md").is_file()
        assert (src_ep_dir / "_cns" / "work" / "S1-02.md").is_file()

        # Release S1-01 back to todo so reassignment can proceed
        epic.release_card(src_ep, "S1-01", status="todo", agent="worker-design", note="done testing claim guard")

        # 3. Invalid targets rejected
        st, bad_self = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={
                "stream_id": "design-sprint",
                "confirm": True,
                "card_action": "reassign",
                "target_stream_id": "design-sprint",
            },
            headers=hdrs,
        )
        assert bad_self["error"] == "invalid_target_stream_id" and st == 400

        st, bad_table = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={
                "stream_id": "design-sprint",
                "confirm": True,
                "card_action": "reassign",
                "target_stream_id": "watchlist",
            },
            headers=hdrs,
        )
        assert st == 400 and bad_table["error"] == "invalid_target_stream"

        # 4. Reassign into 'epics' -> S1-01 auto-renumbered to S1-02 (wait: S1-02 is also coming, so S1-01->S1-02 and S1-02->S1-03!)
        st, re_res = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={
                "stream_id": "design-sprint",
                "confirm": True,
                "card_action": "reassign",
                "target_stream_id": "epics",
            },
            headers=hdrs,
        )
        assert st == 200, re_res
        assert re_res["ok"] is True
        assert re_res["target_stream_id"] == "epics"
        moved = {m["old_id"]: m for m in re_res["moved_cards"]}
        assert moved["S1-01"]["new_id"] == "S1-02"
        assert moved["S1-01"]["renamed"] is True
        assert moved["S1-02"]["new_id"] == "S1-03"
        assert moved["S1-02"]["renamed"] is True

        # Check target epic cards on disk, History bullet, H1 update, and remapped depends_on
        target_ep = epic.load_epic(repo / "specs" / "EPIC_001_ALP")
        t_cards, t_errs = epic.load_cards(target_ep)
        assert not t_errs
        assert set(t_cards.keys()) == {"S1-01", "S1-02", "S1-03"}
        assert t_cards["S1-01"].title == "Existing Alpha Task"
        assert t_cards["S1-02"].title == "Wireframe Flow"
        assert t_cards["S1-03"].title == "Prototype Review"
        assert t_cards["S1-03"].deps == ["S1-02"]

        c2_text = (target_ep.work / "S1-02.md").read_text(encoding="utf-8")
        assert "# S1-02 — Wireframe Flow" in c2_text
        assert "Reassigned from stream design-sprint (S1-01)" in c2_text

        c3_text = (target_ep.work / "S1-03.md").read_text(encoding="utf-8")
        assert "# S1-03 — Prototype Review" in c3_text
        assert "Reassigned from stream design-sprint (S1-02)" in c3_text

        # Source stream removed from config & empty scaffold cleaned up
        assert "design-sprint" not in {s["id"] for s in re_res["snapshot"]["streams"]}
        assert not src_ep_dir.exists()
    finally:
        srv.server_close()


def test_delete_nonempty_stream_archive_config_only_preserves_files(tmp_path: Path) -> None:
    repo, cfg_path = _make_repo(tmp_path)
    srv = cns_site.create_live_server(repo, port=0, config_path=cfg_path, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        st, cr = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "Legacy Archive", "id": "legacy-arc"},
            headers=hdrs,
        )
        assert st == 200
        ep_dir = repo / cr["stream"]["path"]

        st, qa = _dispatch(
            srv,
            "POST",
            "/api/card/quick-add",
            body={"epic_id": cr["epic_id"], "title": "Kept On Disk", "stage": "S1"},
            headers=hdrs,
        )
        assert st == 200
        card_file = ep_dir / "_cns" / "work" / "S1-01.md"
        assert card_file.is_file()

        st, arch = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={
                "stream_id": "legacy-arc",
                "confirm": True,
                "card_action": "archive_config_only",
            },
            headers=hdrs,
        )
        assert st == 200, arch
        assert arch["files_preserved"] is True
        assert card_file.is_file()
        assert "legacy-arc" not in {s["id"] for s in arch["snapshot"]["streams"]}
        # Crucially, preserved files under specs/STREAMS/legacy-arc/ must NOT leak into 'epics'
        assert [e["id"] for e in arch["snapshot"]["epics"] if e["stream_id"] == "epics"] == ["EPIC_001_ALP"]
    finally:
        srv.server_close()


def test_framework_repo_layout_shared_and_private_streams(tmp_path: Path) -> None:
    """Verify EOS repo layout (framework/cns_repo_config.yaml, no eos/ dir) writes private streams to .eos-local/."""
    repo = tmp_path / "cns_src_layout"
    (repo / "framework").mkdir(parents=True)
    fw_cfg = repo / "framework" / "cns_repo_config.yaml"
    fw_cfg.write_text(
        "repo_id: eos-framework-layout\n"
        "approval_authority: Project Owner\n"
        "worktree:\n"
        "  enabled: false\n"
        "validate:\n"
        "  worktree_check: false\n"
        "brief:\n"
        "  footer_template: portable\n",
        encoding="utf-8",
    )
    epic.init_epic(repo / "specs" / "EPIC_001_COR", "EPIC_001_COR", "Core EOS", light=False)

    srv = cns_site.create_live_server(repo, port=0, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        st, shared_res = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "FW Shared", "id": "fw-shared"},
            headers=hdrs,
        )
        assert st == 200, shared_res
        assert "fw-shared" in fw_cfg.read_text(encoding="utf-8")

        st, priv_res = _dispatch(
            srv,
            "POST",
            "/api/stream/create",
            body={"title": "FW Private", "id": "fw-private", "private": True},
            headers=hdrs,
        )
        assert st == 200, priv_res
        local_file = repo / ".cns-local" / "cns_local_streams.yaml"
        assert local_file.is_file()
        assert not (repo / "framework" / "cns_local_streams.yaml").exists()
        assert "fw-private" in local_file.read_text(encoding="utf-8")

        snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
        by_id = {s["id"]: s for s in snap["streams"]}
        assert by_id["fw-shared"]["deletable"] is True
        assert by_id["fw-private"]["deletable"] is True
        assert by_id["fw-private"]["private"] is True
        assert by_id["epics"]["deletable"] is False
    finally:
        srv.server_close()


def test_reassign_extra_streams_fails_closed_before_mutation_and_rejects_symlink_config(tmp_path: Path) -> None:
    """P1/P2 verifier regression: --extra-streams reassign must return 403 with zero disk mutations; intra-repo symlink config rejected."""
    repo, _cfg = _make_repo(tmp_path)
    ext_epic_dir = repo / "specs" / "STREAMS" / "ext-custom" / "EPIC_001_EXT"
    epic.init_epic(ext_epic_dir, "EPIC_001_EXT", "External Custom Stream", light=False)
    ext_card = ext_epic_dir / "_cns" / "work" / "S1-01.md"
    ext_card.write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"External stream card\"\n"
        "stage: S1\n"
        "lane: null\n"
        "gate: null\n"
        "status: todo\n"
        "owner: null\n"
        "depends_on: []\n"
        "decisions: []\n"
        "spec: []\n"
        "evidence: []\n"
        "created: \"2026-12-07\"\n"
        "created_by: owner\n"
        "updated: \"2026-12-07\"\n"
        "---\n\n"
        "# S1-01 — External stream card\n\n## History\n- 2026-12-07 07:00 ET — created.\n",
        encoding="utf-8",
    )
    extra_streams_yaml = tmp_path / "external_extra_streams.yaml"
    extra_streams_yaml.write_text(
        "streams:\n"
        "  - id: ext-custom\n"
        "    title: External Custom\n"
        "    kind: cns_epics\n"
        "    path: specs/STREAMS/ext-custom\n"
        "    custom: true\n",
        encoding="utf-8",
    )

    srv = cns_site.create_live_server(
        repo,
        port=0,
        writable=True,
        extra_streams_path=extra_streams_yaml,
        epic_mod=epic,
    )
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}
        st, res = _dispatch(
            srv,
            "POST",
            "/api/stream/delete",
            body={
                "stream_id": "ext-custom",
                "confirm": True,
                "card_action": "reassign",
                "target_stream_id": "epics",
            },
            headers=hdrs,
        )
        assert st == 403, res
        assert res.get("error") == "external_stream_protected"
        # Source card MUST remain intact and NOT moved/renumbered into EPIC_001_ALP
        assert ext_card.is_file(), "Source card must never be deleted when external stream delete fails closed"
        assert not (repo / "specs" / "EPIC_001_ALP" / "_cns" / "work" / "S1-02.md").exists()

        # Intra-repo symlink config must be rejected before .resolve()
        decoy = repo / "decoy.yaml"
        decoy.write_text("streams: []\n", encoding="utf-8")
        local_cfg = repo / "eos" / "cns_local_streams.yaml"
        local_cfg.symlink_to(decoy)
        try:
            st_sym, res_sym = _dispatch(
                srv,
                "POST",
                "/api/stream/delete",
                body={
                    "stream_id": "ext-custom",
                    "confirm": True,
                    "card_action": "archive_config_only",
                },
                headers=hdrs,
            )
            assert st_sym == 400, res_sym
            assert "symlink" in str(res_sym.get("message") or res_sym.get("error") or "").lower()
        finally:
            if local_cfg.is_symlink():
                local_cfg.unlink()
    finally:
        srv.server_close()
