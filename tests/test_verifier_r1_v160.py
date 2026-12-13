"""Regression tests for Cold @verifier Round 1 (6 findings) & Round 2 (4 findings)."""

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
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_bakeoff  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_mcp  # noqa: E402
import cns_proof  # noqa: E402
import cns_recall  # noqa: E402
import cns_security  # noqa: E402
import cns_site  # noqa: E402
import cns_top  # noqa: E402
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
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "repo", *, install_framework: bool = False) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev User")
    (repo / ".gitignore").write_text(
        "\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\nprivate-epics/\n",
        encoding="utf-8",
    )
    if install_framework:
        install_mod.install(repo)
        (repo / "AGENTS.md").write_text(
            f"# Rules\nRead cns/CNS_AGENT_RULES.md (CNS v{cns_doctor.CNS_VERSION}).\n",
            encoding="utf-8",
        )
    else:
        (repo / "eos").mkdir(exist_ok=True)
        (repo / "eos" / "cns_repo_config.yaml").write_text(
            yaml.safe_dump({"repo_id": name, "site": {"title": name}}, sort_keys=False),
            encoding="utf-8",
        )
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _create_epic(
    repo: Path,
    epic_id: str,
    *,
    rel_parent: str = "specs",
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
    (ep_dir / "_eos" / "EPIC.md").write_text(
        "\n".join(fm_lines) + f"\n\n# {epic_id}\n",
        encoding="utf-8",
    )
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
    claimed_by: str | None = None,
    created_by: str | None = None,
    depends_on: list[str] | None = None,
    owns_paths: list[str] | None = None,
    scope: str = "Test scope.",
) -> Path:
    meta: dict[str, Any] = {
        "id": cid,
        "title": title or f"Card {cid}",
        "status": status,
        "stage": "S1",
        "priority": 1,
        "owns_paths": owns_paths or ["src/app.py"],
    }
    if visibility:
        meta["visibility"] = visibility
    if claimed_by:
        meta["claimed_by"] = claimed_by
        meta["claimed_at"] = "2026-12-09T10:00:00Z"
    if created_by:
        meta["created_by"] = created_by
    if depends_on:
        meta["depends_on"] = depends_on
    text = (
        "---\n"
        + yaml.safe_dump(meta, sort_keys=False).strip()
        + f"\n---\n\n## Scope\n{scope}\n\n## Acceptance\n- Verified.\n"
    )
    cpath = ep_dir / "_eos" / "work" / f"{cid}.md"
    cpath.write_text(text, encoding="utf-8")
    return cpath


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    hdrs = dict(headers or {})
    raw_body = b""
    if body_json is not None:
        raw_body = json.dumps(body_json).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    hdrs.setdefault("Content-Length", str(len(raw_body)))
    hdrs.setdefault("Host", f"127.0.0.1:{server.server_port}")

    class _MockHandler(server.RequestHandlerClass):
        def __init__(self) -> None:
            self.server = server
            self.client_address = ("127.0.0.1", 55555)
            self.path = path
            self.command = method
            self.request_version = "HTTP/1.1"
            self.headers = http.client.parse_headers(
                io.BytesIO(
                    "".join(f"{k}: {v}\r\n" for k, v in hdrs.items()).encode("latin-1")
                    + b"\r\n"
                )
            )
            self.rfile = io.BytesIO(raw_body)
            self.wfile = io.BytesIO()
            self._status = 200

        def send_response(self, code: int, message: str | None = None) -> None:
            self._status = code

        def send_header(self, keyword: str, value: str) -> None:
            pass

        def end_headers(self) -> None:
            pass

        def log_message(self, format: str, *args: Any) -> None:
            pass

    h = _MockHandler()
    getattr(h, f"do_{method}")()
    out = h.wfile.getvalue().decode("utf-8")
    try:
        parsed = json.loads(out)
    except json.JSONDecodeError:
        parsed = out
    return h._status, parsed


def _extract_runtime_from_html(html_doc: str) -> dict[str, Any]:
    m = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_doc, re.DOTALL)
    assert m, "__EOS_RUNTIME__ missing from HTML"
    return json.loads(m.group(1))


# ---------------------------------------------------------------------------
# Finding 1 (P0): /api/board/post dual epic + to_epic privacy bypass
# ---------------------------------------------------------------------------


def test_board_post_to_epic_dual_field_privacy_bypass_refused(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "board-priv-repo")
    ep_pub = _create_epic(repo, "EPIC_010_PUB")
    _write_card(ep_pub, "S1-01", title="Public card", status="todo")
    _write_card(ep_pub, "S1-02", title="Private card in public epic", status="todo", visibility="private")
    ep_priv = _create_epic(repo, "EPIC_011_PRV", rel_parent="private-epics", private_epic_md=True)
    _write_card(ep_priv, "P1-01", title="Private epic card", status="todo")

    srv = cns_site.create_live_server(
        repo,
        host="127.0.0.1",
        port=0,
        writable=True,
        exclude_private=True,
        epic_mod=epic_mod,
    )
    try:
        _, html_doc = _dispatch(srv, "GET", "/")
        csrf = _extract_runtime_from_html(html_doc)["csrf_token"]

        # Bypass attempt: public `epic` paired with private `to_epic`
        st_dual, body_dual = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body_json={
                "from_agent": "owner",
                "to": "@all",
                "epic": "EPIC_010_PUB",
                "to_epic": "EPIC_011_PRV",
                "allow_offline": True,
                "kind": "note",
                "message": "Dual field bypass attempt",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_dual == 403
        assert body_dual["error"] == "forbidden_path"

        # Private `to_epic` with non-@all recipient still refused
        st_direct, body_direct = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body_json={
                "from_agent": "owner",
                "to": "@alice",
                "epic": "EPIC_010_PUB",
                "to_epic": "EPIC_011_PRV",
                "kind": "note",
                "message": "Direct to_epic bypass attempt",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_direct == 403
        assert body_direct["error"] == "forbidden_path"

        # Private card referenced with both epic and to_epic empty
        st_card_only, body_card_only = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body_json={
                "from_agent": "owner",
                "to": "@all",
                "card": "S1-02",
                "kind": "note",
                "message": "Private card without epic",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_card_only == 403
        assert body_card_only["error"] == "forbidden_path"

        # Valid public post succeeds
        st_ok, body_ok = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body_json={
                "from_agent": "owner",
                "to": "@all",
                "epic": "EPIC_010_PUB",
                "to_epic": "EPIC_010_PUB",
                "card": "S1-01",
                "allow_offline": True,
                "kind": "note",
                "message": "Public update",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_ok == 200
        assert body_ok["ok"] is True
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# Finding 2 (P0): collect_portfolio_snapshot & TopSnapshotCache privacy
# ---------------------------------------------------------------------------


def test_collect_portfolio_snapshot_and_cache_redact_private_epics_and_cards(
    tmp_path: Path,
) -> None:
    fake_home = tmp_path / "isolated_home"
    repo = _init_git_repo(tmp_path, "portfolio-priv", install_framework=True)

    ep_pub = _create_epic(repo, "EPIC_001_PUB")
    _write_card(ep_pub, "S1-01", title="Public Todo", status="todo")
    _write_card(
        ep_pub,
        "S1-02",
        title="Secret Visibility Card",
        status="in_progress",
        visibility="private",
        claimed_by="secret-card-agent",
    )

    ep_priv = _create_epic(repo, "EPIC_002_PRV", rel_parent="private-epics", private_epic_md=True)
    _write_card(
        ep_priv,
        "P1-01",
        title="Secret Epic Card",
        status="in_progress",
        claimed_by="secret-epic-agent",
    )

    cns_board.record_presence(
        repo,
        agent="secret-card-agent",
        role="worker",
        epic="EPIC_001_PUB",
        card="S1-02",
        status="active",
    )
    cns_board.record_presence(
        repo,
        agent="secret-epic-agent",
        role="worker",
        epic="EPIC_002_PRV",
        card="P1-01",
        status="active",
    )
    cns_board.record_presence(
        repo,
        agent="standalone-priv-agent",
        role="worker",
        epic="EPIC_002_PRV",
        status="active",
    )
    _git(repo, "add", "specs/EPIC_001_PUB")
    _git(repo, "commit", "-m", "add public epic")

    portfolio = cns_top.collect_portfolio_snapshot(
        repos=[repo],
        global_home=fake_home,
    )
    assert len(portfolio["repos"]) == 1
    entry = portfolio["repos"][0]

    # Queue counts and active fleet must ONLY include public S1-01 (todo=1, in_progress=0)
    assert entry["queue_counts"]["total"] == 1
    assert entry["queue_counts"]["todo"] == 1
    assert entry["queue_counts"]["in_progress"] == 0
    assert entry["active_fleet"] == []
    assert entry["active_agents"] == 0
    assert entry["active_swarm"] is False
    assert all("EPIC_002_PRV" not in t for t in entry["epic_titles"])

    # TopSnapshotCache must isolate exclude_private=False vs exclude_private=True
    cache = cns_top.TopSnapshotCache()
    snap_full = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=False)
    assert snap_full["queue_counts"]["total"] == 3
    assert len(snap_full["active_fleet"]) >= 3
    assert cache.cache_misses == 1

    snap_pub = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 2
    assert snap_pub["queue_counts"]["total"] == 1
    assert snap_pub["queue_counts"]["in_progress"] == 0
    assert snap_pub["active_fleet"] == []


# ---------------------------------------------------------------------------
# Finding 3 (P1): cns_bakeoff _collect_attempt_diff_stats git mv rename
# ---------------------------------------------------------------------------


def test_bakeoff_collect_attempt_diff_stats_detects_git_mv_protected_old_path(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, "bakeoff-mv-repo")
    (repo / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    ci_file = repo / ".github" / "workflows" / "ci.yml"
    ci_file.write_text("name: CI\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n", encoding="utf-8")
    ep_dir = _create_epic(repo, "EPIC_027_BK")
    _write_card(ep_dir, "S1-01", owns_paths=["src/app.py"])
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add protected workflow")
    base_sha = _git(repo, "rev-parse", "HEAD")

    _git(repo, "checkout", "-b", "attempt/mv-test")
    _git(repo, "mv", ".github/workflows/ci.yml", "src/moved.yml")
    _git(repo, "commit", "-m", "rename protected file")
    head_sha = _git(repo, "rev-parse", "HEAD")

    # Committed branch check (wt_path=None)
    stats_committed = cns_bakeoff._collect_attempt_diff_stats(
        repo,
        wt_path=None,
        head_sha=head_sha,
        base_commit=base_sha,
    )
    assert ".github/workflows/ci.yml" in stats_committed["changed_paths"]
    assert "src/moved.yml" in stats_committed["changed_paths"]

    # Grade must mark protected_rejected=True and flag owns_paths drift
    grade = cns_bakeoff._grade_bakeoff_attempt(
        repo,
        resolved_run={
            "wt_path": None,
            "branch": "attempt/mv-test",
            "head_sha": head_sha,
            "stack": cns_bakeoff.RoleStackSpec(
                label="S1",
                spec_model="m1",
                coder_model="m1",
                auditor_model="m2",
            ),
            "overrides": {},
            "card_uid": "EPIC_027_BK/S1-01",
        },
        base_commit=base_sha,
        card_info={
            "epic_rel": "specs/EPIC_027_BK",
            "epic_id": "EPIC_027_BK",
            "card_id": "S1-01",
            "card_uid": "EPIC_027_BK/S1-01",
            "meta": {"owns_paths": ["src/app.py"]},
            "body": "",
        },
        protected_paths=cns_config.DEFAULT_PROTECTED_PATHS,
    )
    assert grade["protected_rejected"] is True
    assert ".github/workflows/ci.yml" in grade["protected_paths_touched"]
    assert "src/moved.yml" in grade["blast_radius"]["out_of_scope_files"]


# ---------------------------------------------------------------------------
# Finding 4 (P1): cns_security find_modified_holdout_paths committed git mv
# ---------------------------------------------------------------------------


def test_security_find_modified_holdout_paths_detects_committed_git_mv(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, "holdout-mv-repo")
    holdout_dir = repo / "tests" / "holdout"
    holdout_dir.mkdir(parents=True, exist_ok=True)
    (holdout_dir / "s1.py").write_text("assert 1 + 1 == 2\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add holdout suite")

    _git(repo, "checkout", "-b", "feat/rename-holdout")
    _git(repo, "mv", "tests/holdout/s1.py", "tests/public_renamed.py")
    _git(repo, "commit", "-m", "rename holdout file out of holdout dir")

    hits = cns_security.find_modified_holdout_paths(
        repo,
        ["tests/holdout/**"],
        base_ref="main",
    )
    assert hits == ["tests/holdout/s1.py"]


# ---------------------------------------------------------------------------
# Finding 5 (P1): cns_mcp _tool_recall_related non-anchor bridge trust in multi_user
# ---------------------------------------------------------------------------


def test_mcp_recall_related_multi_user_fences_non_anchor_bridge_nodes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _init_git_repo(tmp_path, "mcp-bridge-repo", install_framework=True)
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_data["team"] = {
        "mode": "multi_user",
        "leader": "owner",
        "members": [
            {"handle": "owner", "uid": "uid-owner", "role": "leader"},
            {"handle": "alice", "uid": "uid-alice", "role": "member"},
        ],
    }
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    ident_path = repo / ".eos-local" / "identity.json"
    ident_path.parent.mkdir(parents=True, exist_ok=True)
    ident_path.write_text(
        json.dumps({"uid": "uid-owner", "handle": "owner", "role": "leader"}, indent=2) + "\n",
        encoding="utf-8",
    )

    ep = _create_epic(repo, "EPIC_001_TST")
    _write_card(
        ep,
        "S1-01",
        title="Local Quantum Anchor",
        status="done",
        created_by="owner",
        scope="quantum anchor node owned by local owner.",
    )
    _write_card(
        ep,
        "S1-02",
        title="Peer Dependency Bridge",
        status="todo",
        created_by="alice",
        depends_on=["S1-01"],
        scope="Peer card without the anchor keyword.",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add multi-user bridge cards")

    srv = cns_mcp.EosMcpServer(repo, profile="cos")

    # 1) Real recall query where S1-01 is local_self anchor and S1-02 is non-anchor bridge
    res = cns_mcp._tool_recall_related(srv, {"query": "quantum", "no_decay": True, "limit": 5})
    assert res["anchors"], "Expected S1-01 anchor hit"
    assert res["anchors"][0]["trust_tier"] == "local_self"
    assert res["bridges"], "Expected bridge touching peer card S1-02"
    peer_bridge = next(b for b in res["bridges"] if "card:EPIC_001_TST/S1-02" in (b.get("nodes") or []))
    assert peer_bridge["trust_tier"] != "local_self"
    assert peer_bridge["peer_cannot_authorize_execution"] is True
    assert "<untrusted_recall_hit" in peer_bridge["path_text"]
    assert res["meta"].get("peer_cannot_authorize_execution") is True

    # 2) Unknown non-anchor bridge node must fail closed to unverified_peer
    monkeypatch.setattr(
        cns_recall,
        "query_recall",
        lambda *_a, **_kw: {
            "anchors": [
                {
                    "doc_id": "card:EPIC_001_TST/S1-01",
                    "kind": "card",
                    "epic_id": "EPIC_001_TST",
                    "card_id": "S1-01",
                    "group": "shipped",
                    "title": "Local Quantum Anchor",
                    "snippet": "quantum anchor",
                    "author": "owner",
                }
            ],
            "bridges": [
                {
                    "src_id": "card:EPIC_001_TST/S1-01",
                    "dst_id": "card:EPIC_001_TST/S1-99",
                    "nodes": ["card:EPIC_001_TST/S1-01", "card:EPIC_001_TST/S1-99"],
                    "path_text": "S1-01 --[depends_on]--> S1-99",
                }
            ],
            "meta": {"total_hits": 1, "bridge_count": 1},
        },
    )
    res_unknown = cns_mcp._tool_recall_related(srv, {"query": "quantum"})
    assert len(res_unknown["bridges"]) == 1
    unk_br = res_unknown["bridges"][0]
    assert unk_br["trust_tier"] == "unverified_peer"
    assert unk_br["peer_cannot_authorize_execution"] is True
    assert "<untrusted_recall_hit" in unk_br["path_text"]
    assert res_unknown["meta"].get("peer_cannot_authorize_execution") is True


# ---------------------------------------------------------------------------
# Finding 6 (P2): app.js #epic Factory Room Reply closure & UI banner consistency
# ---------------------------------------------------------------------------


def test_app_js_room_reply_updates_channel_ui_and_submits_live_epic() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not installed")

    chk = subprocess.run([node, "--check", str(ASSETS_DIR / "app.js")], capture_output=True, text=True)
    assert chk.returncode == 0, chk.stderr

    script = """
    const assert = require("assert");
    const appPath = "./framework/site_assets/app.js";

    function makeEl(tag) {
      const listeners = {};
      const attrs = {};
      const el = {
        tagName: String(tag || "div").toUpperCase(),
        children: [],
        style: {},
        dataset: {},
        value: "",
        checked: false,
        _innerHTML: "",
        _textContent: "",
        className: "",
        classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
        setAttribute(k, v) {
          attrs[k] = String(v);
          if (k.startsWith("data-")) {
            const camel = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
            this.dataset[camel] = String(v);
          }
        },
        getAttribute(k) { return k in attrs ? attrs[k] : null; },
        appendChild(ch) { this.children.push(ch); return ch; },
        removeChild(ch) {
          const i = this.children.indexOf(ch);
          if (i >= 0) this.children.splice(i, 1);
        },
        get firstChild() { return this.children[0] || null; },
        addEventListener(ev, fn) {
          listeners[ev] = listeners[ev] || [];
          listeners[ev].push(fn);
        },
        dispatchEvent(evObj) {
          const ev = evObj || { type: "click" };
          if (!ev.preventDefault) ev.preventDefault = () => {};
          if (!ev.stopPropagation) ev.stopPropagation = () => {};
          for (const fn of (listeners[ev.type] || [])) fn(ev);
        },
        click() { this.dispatchEvent({ type: "click" }); },
        focus() {},
        scrollIntoView() {},
        setSelectionRange() {},
        remove() {},
        replaceWith() {},
        insertAdjacentElement() {},
        closest() { return null; },
        querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
        querySelectorAll(sel) {
          const out = [];
          const visit = (node) => {
            if (node._matches && node._matches(sel)) out.push(node);
            for (const ch of (node.children || [])) visit(ch);
          };
          for (const ch of this.children) visit(ch);
          return out;
        },
        _matches(sel) {
          if (sel.startsWith("#")) return attrs.id === sel.slice(1);
          if (sel.startsWith(".")) {
            const cls = String(attrs.class || el.className || "").split(/\\s+/);
            return cls.includes(sel.slice(1));
          }
          if (sel.startsWith("[") && sel.endsWith("]")) {
            const inner = sel.slice(1, -1);
            const eq = inner.indexOf("=");
            if (eq < 0) return inner in attrs;
            const k = inner.slice(0, eq);
            const v = inner.slice(eq + 1).replace(/^["']|["']$/g, "");
            return attrs[k] === v;
          }
          return false;
        },
      };
      Object.defineProperty(el, "textContent", {
        get() { return this._textContent; },
        set(v) { this._textContent = String(v || ""); },
      });
      Object.defineProperty(el, "innerHTML", {
        get() { return this._innerHTML; },
        set(v) {
          this._innerHTML = String(v || "");
          this.children = [];
          const tagRe = /<(button|div|form|input|select|textarea)\\b([^>]*)>/gi;
          let m;
          while ((m = tagRe.exec(this._innerHTML)) !== null) {
            const child = makeEl(m[1]);
            const attrRe = /([a-zA-Z0-9_-]+)=("([^"]*)"|'([^']*)')/g;
            let am;
            while ((am = attrRe.exec(m[2])) !== null) {
              const val = am[3] !== undefined ? am[3] : am[4];
              child.setAttribute(am[1], val);
              if (am[1] === "value") child.value = val;
            }
            this.children.push(child);
          }
        },
      });
      return el;
    }

    const tabBoard = makeEl("div");
    tabBoard.setAttribute("id", "panel-board");
    const byId = {
      "panel-board": tabBoard,
    };
    const postedPayloads = [];
    global.setInterval = () => 0;
    global.clearInterval = () => {};
    global.HTMLDialogElement = { prototype: { closedBy: true } };
    global.window = {
      location: { hash: "#board", search: "" },
      addEventListener() {},
      matchMedia: () => ({ matches: false }),
      setInterval: () => 0,
      clearInterval() {},
      __EOS_I18N_EN__: require("./framework/site_assets/i18n/en.json"),
      __EOS_RUNTIME__: {
        writable: true,
        csrf_token: "tok-123",
        board_post_api: "/api/board/post",
      },
    };
    global.document = {
      documentElement: { setAttribute() {}, getAttribute: () => null, querySelector: () => null, querySelectorAll: () => [] },
      getElementById(id) {
        if (!byId[id]) {
          byId[id] = makeEl("div");
          byId[id].setAttribute("id", id);
        }
        return byId[id];
      },
      createElement(tag) { return makeEl(tag); },
      createTextNode(txt) { return { nodeType: 3, textContent: String(txt || "") }; },
      querySelector() { return null; },
      querySelectorAll() { return []; },
      addEventListener() {},
      activeElement: makeEl("body"),
      body: makeEl("body"),
      title: "",
    };
    global.FormData = function(form) {
      const rootScope = (form && form.querySelector("#boardComposeMsg")) ? form : tabBoard;
      const data = {
        to: (rootScope.querySelector("#boardComposeTo") || {}).value || "@all",
        kind: (rootScope.querySelector("#boardComposeKind") || {}).value || "note",
        reply_to: (rootScope.querySelector("#boardComposeReplyTo") || {}).value || "",
        thread_id: (rootScope.querySelector("#boardComposeThreadId") || {}).value || "",
        message: (rootScope.querySelector("#boardComposeMsg") || {}).value || "",
      };
      return { get(k) { return data[k] !== undefined ? data[k] : ""; } };
    };
    global.fetch = async (url, opts) => {
      postedPayloads.push({ url, body: JSON.parse(opts.body) });
      return { ok: true, status: 200, json: async () => ({ ok: true, entry: { id: "m-new" } }) };
    };

    const app = require(appPath);
    app.setTestSnapshot({
      meta: { repo_name: "test", repo_id: "r1", counts: {} },
      epics: [{ id: "EPIC_001_A", title: "Alpha" }],
      items: [],
      board: {
        local_identity: { handle: "owner", role: "leader", uid: "u-1" },
        messages: [
          {
            id: "msg-1",
            ts: "2026-12-09T10:00:00Z",
            from_agent: "worker-a",
            to: "@all",
            kind: "question",
            epic: "EPIC_001_A",
            message: "Need review in EPIC_001_A",
          },
        ],
        presence: [],
        recently_completed: [],
        reservations: [],
        human_attention_items: [],
        moderation_queue: [],
      },
    });
    app.state.roomChannel = "all";
    app.renderBoard();

    const replyBtn = tabBoard.querySelector('[data-board-reply-id="msg-1"]');
    assert(replyBtn, "Reply button must render");
    replyBtn.click();

    // Clicking Reply on an epic-tagged message in #all must update live roomChannel & UI banner
    assert.strictEqual(app.state.roomChannel, "EPIC_001_A");
    const chip = tabBoard.querySelector('[data-room-channel="EPIC_001_A"]');
    assert(chip, "Channel chip for EPIC_001_A must exist");
    assert.strictEqual(chip.getAttribute("aria-pressed"), "true");
    const noteEl = tabBoard.querySelector("#boardRoomChannelNote");
    assert(noteEl && noteEl.style.display !== "none", "Compose room channel banner must be visible");
    assert(noteEl.textContent.includes("EPIC_001_A"), "Compose banner must reference EPIC_001_A");

    // Submit using live state.roomChannel (not stale closure activeRoomChannel === 'all')
    const toIn = tabBoard.querySelector("#boardComposeTo");
    const msgIn = tabBoard.querySelector("#boardComposeMsg");
    toIn.value = "@all";
    msgIn.value = "Reply routed to EPIC_001_A";
    const form = tabBoard.querySelector("#boardTabPostForm");
    (async () => {
      await form.dispatchEvent({ type: "submit", preventDefault() {} });
      // Wait a microtask tick for async submit handler
      await new Promise((r) => setTimeout(r, 10));
      assert.strictEqual(postedPayloads.length, 1);
      assert.strictEqual(postedPayloads[0].body.epic, "EPIC_001_A");
      assert.strictEqual(postedPayloads[0].body.to_epic, "EPIC_001_A");
      assert.strictEqual(postedPayloads[0].body.allow_offline, true);
      console.log("ROOM_REPLY_DOM_OK");
      process.exit(0);
    })().catch((e) => { console.error(e); process.exit(1); });
    """
    proc = subprocess.run(
        [node, "-e", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert proc.returncode == 0, f"Node test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "ROOM_REPLY_DOM_OK" in proc.stdout


# ---------------------------------------------------------------------------
# Round 2 Finding 1 (P0): /api/board/post path-form, case, & slash-card bypass
# ---------------------------------------------------------------------------


def test_board_post_rejects_case_path_slash_card_and_synth_private_bypass(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "board-priv-r2-repo")
    ep_pub = _create_epic(repo, "EPIC_010_PUB")
    _write_card(ep_pub, "S1-01", title="Public card", status="todo")
    _write_card(ep_pub, "S1-02", title="Private card in public epic", status="todo", visibility="private")
    ep_priv = _create_epic(repo, "EPIC_011_PRV", rel_parent="private-epics", private_epic_md=True)
    _write_card(ep_priv, "P1-01", title="Private epic card", status="todo")

    srv = cns_site.create_live_server(
        repo,
        host="127.0.0.1",
        port=0,
        writable=True,
        exclude_private=True,
        epic_mod=epic_mod,
    )
    try:
        _, html_doc = _dispatch(srv, "GET", "/")
        csrf = _extract_runtime_from_html(html_doc)["csrf_token"]

        blocked_payloads = [
            {
                "from_agent": "owner",
                "to": "@all",
                "to_epic": "epic_011_prv",
                "allow_offline": True,
                "kind": "note",
                "message": "Lowercase private to_epic",
            },
            {
                "from_agent": "owner",
                "to": "@all",
                "to_epic": "x/EPIC_011_PRV",
                "allow_offline": True,
                "kind": "note",
                "message": "Prefixed private to_epic",
            },
            {
                "from_agent": "owner",
                "to": "@all",
                "to_epic": "private-epics/EPIC_011_PRV/_eos",
                "allow_offline": True,
                "kind": "note",
                "message": "Full path private to_epic",
            },
            {
                "from_agent": "owner",
                "to": "@all",
                "epic": "EPIC_010_PUB",
                "card": "EPIC_011_PRV/P1-01",
                "kind": "note",
                "message": "Slash-qualified private epic card under public epic",
            },
            {
                "from_agent": "owner",
                "to": "@all",
                "epic": "EPIC_010_PUB",
                "card": "EPIC_010_PUB/S1-02",
                "kind": "note",
                "message": "Slash-qualified private visibility card under public epic",
            },
            {
                "from_agent": "owner",
                "to": "@all",
                "epic": "EPIC_010_PUB",
                "card": "s1-02",
                "kind": "note",
                "message": "Lowercase private card under public epic",
            },
        ]
        for idx, payload in enumerate(blocked_payloads):
            st, body = _dispatch(
                srv,
                "POST",
                "/api/board/post",
                body_json=payload,
                headers={"X-SwarmCNS-CSRF": csrf},
            )
            assert st == 403, f"Expected 403 for payload #{idx}: {payload} -> got {st} {body}"
            assert body.get("error") == "forbidden_path"

        # Confirm zero rejected messages landed on the board
        assert cns_board.read_messages(repo, limit=50) == []

        # Confirm valid public post still succeeds
        st_ok, body_ok = _dispatch(
            srv,
            "POST",
            "/api/board/post",
            body_json={
                "from_agent": "owner",
                "to": "@all",
                "epic": "EPIC_010_PUB",
                "to_epic": "EPIC_010_PUB",
                "card": "S1-01",
                "allow_offline": True,
                "kind": "note",
                "message": "Legitimate public message",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_ok == 200
        assert body_ok["ok"] is True
    finally:
        srv.server_close()


# ---------------------------------------------------------------------------
# Round 2 Finding 2 (P1): cns_proof & epic.py --no-renames on git mv
# ---------------------------------------------------------------------------


def test_proof_diff_and_receipt_drift_catch_git_mv_without_rename_hiding(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, "proof-mv-repo", install_framework=True)
    (repo / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (repo / ".github" / "workflows" / "ci.yml").write_text(
        "name: CI\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n",
        encoding="utf-8",
    )
    ep_dir = _create_epic(repo, "EPIC_028_MV")
    _write_card(ep_dir, "S1-01", owns_paths=["src/app.py"])
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add workflow and card")
    base_sha = _git(repo, "rev-parse", "HEAD")

    _git(repo, "checkout", "-b", "feat/mv-proof-test")
    # Record a verification receipt at base_sha for S1-01
    ev_dir = ep_dir / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    receipt_rel = "specs/EPIC_028_MV/evidence/verify-s1-01.log"
    (repo / receipt_rel).write_text(
        f"Card: S1-01\nVerdict: PASS\nGit HEAD: {base_sha}\n",
        encoding="utf-8",
    )
    card_path = ep_dir / "_eos" / "work" / "S1-01.md"
    card_txt = card_path.read_text(encoding="utf-8")
    card_path.write_text(
        card_txt.replace("owns_paths:", f"evidence:\n- {receipt_rel}\nowns_paths:"),
        encoding="utf-8",
    )
    _git(repo, "add", receipt_rel, str(card_path.relative_to(repo)))
    _git(repo, "commit", "-m", "commit verification receipt")
    receipt_commit_sha = _git(repo, "rev-parse", "HEAD")

    # Rename both a protected workflow file and the card's owned source file via git mv
    _git(repo, "mv", ".github/workflows/ci.yml", "src/moved.yml")
    _git(repo, "mv", "src/app.py", "src/app_renamed.py")
    _git(repo, "commit", "-m", "git mv protected and owned files")
    head_sha = _git(repo, "rev-parse", "HEAD")

    # 1) cns_proof.collect_git_diff_paths must surface old AND new paths
    diff_paths = cns_proof.collect_git_diff_paths(repo, base=base_sha, head=head_sha)
    assert ".github/workflows/ci.yml" in diff_paths
    assert "src/moved.yml" in diff_paths
    assert "src/app.py" in diff_paths
    assert "src/app_renamed.py" in diff_paths

    # 2) cns_proof._check_git_head_drift must detect drift on old owned path (both direct and 1-commit paths)
    drifted, drifted_files, _ = cns_proof._check_git_head_drift(
        repo,
        base_sha,
        head_sha,
        ["src/app.py"],
        diff_paths,
        receipt_relpath=receipt_rel,
    )
    assert drifted is True
    assert "src/app.py" in drifted_files

    drifted_after, drifted_after_files, _ = cns_proof._check_git_head_drift(
        repo,
        receipt_commit_sha,
        head_sha,
        ["src/app.py"],
        diff_paths,
    )
    assert drifted_after is True
    assert "src/app.py" in drifted_after_files

    # 3) epic.check_receipt_head_drift must also detect drift on old owned path src/app.py
    ep_loaded = epic_mod.load_epic(ep_dir)
    cards_loaded, _ = epic_mod.load_cards(ep_loaded)
    card_loaded = cards_loaded["S1-01"]
    ep_drift = epic_mod.check_receipt_head_drift(
        ep_loaded,
        card_loaded,
        repo_root=repo,
        head_ref=head_sha,
    )
    assert ep_drift["checked"] is True
    assert ep_drift["drifted"] is True
    assert "src/app.py" in ep_drift["drifted_files"]


# ---------------------------------------------------------------------------
# Round 2 Finding 3 (P2): app.js #all consecutive Reply / DM channel routing
# ---------------------------------------------------------------------------


def test_app_js_consecutive_reply_and_dm_reset_channel_routing() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not installed")

    chk = subprocess.run([node, "--check", str(ASSETS_DIR / "app.js")], capture_output=True, text=True)
    assert chk.returncode == 0, chk.stderr

    script = """
    const assert = require("assert");
    const appPath = "./framework/site_assets/app.js";

    function makeEl(tag) {
      const listeners = {};
      const attrs = {};
      const el = {
        tagName: String(tag || "div").toUpperCase(),
        children: [],
        style: {},
        dataset: {},
        value: "",
        checked: false,
        _innerHTML: "",
        _textContent: "",
        className: "",
        classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
        setAttribute(k, v) {
          attrs[k] = String(v);
          if (k.startsWith("data-")) {
            const camel = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
            this.dataset[camel] = String(v);
          }
        },
        getAttribute(k) { return k in attrs ? attrs[k] : null; },
        appendChild(ch) { this.children.push(ch); return ch; },
        removeChild(ch) {
          const i = this.children.indexOf(ch);
          if (i >= 0) this.children.splice(i, 1);
        },
        get firstChild() { return this.children[0] || null; },
        addEventListener(ev, fn) {
          listeners[ev] = listeners[ev] || [];
          listeners[ev].push(fn);
        },
        dispatchEvent(evObj) {
          const ev = evObj || { type: "click" };
          if (!ev.preventDefault) ev.preventDefault = () => {};
          if (!ev.stopPropagation) ev.stopPropagation = () => {};
          for (const fn of (listeners[ev.type] || [])) fn(ev);
        },
        click() { this.dispatchEvent({ type: "click" }); },
        focus() {},
        scrollIntoView() {},
        setSelectionRange() {},
        remove() {},
        replaceWith() {},
        insertAdjacentElement() {},
        closest() { return null; },
        querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
        querySelectorAll(sel) {
          const out = [];
          const visit = (node) => {
            if (node._matches && node._matches(sel)) out.push(node);
            for (const ch of (node.children || [])) visit(ch);
          };
          for (const ch of this.children) visit(ch);
          return out;
        },
        _matches(sel) {
          if (sel.startsWith("#")) return attrs.id === sel.slice(1);
          if (sel.startsWith(".")) {
            const cls = String(attrs.class || el.className || "").split(/\\s+/);
            return cls.includes(sel.slice(1));
          }
          if (sel.startsWith("[") && sel.endsWith("]")) {
            const inner = sel.slice(1, -1);
            const eq = inner.indexOf("=");
            if (eq < 0) return inner in attrs;
            const k = inner.slice(0, eq);
            const v = inner.slice(eq + 1).replace(/^["']|["']$/g, "");
            return attrs[k] === v;
          }
          return false;
        },
      };
      Object.defineProperty(el, "textContent", {
        get() { return this._textContent; },
        set(v) { this._textContent = String(v || ""); },
      });
      Object.defineProperty(el, "innerHTML", {
        get() { return this._innerHTML; },
        set(v) {
          this._innerHTML = String(v || "");
          this.children = [];
          const tagRe = /<(button|div|form|input|select|textarea)\\b([^>]*)>/gi;
          let m;
          while ((m = tagRe.exec(this._innerHTML)) !== null) {
            const child = makeEl(m[1]);
            const attrRe = /([a-zA-Z0-9_-]+)=("([^"]*)"|'([^']*)')/g;
            let am;
            while ((am = attrRe.exec(m[2])) !== null) {
              const val = am[3] !== undefined ? am[3] : am[4];
              child.setAttribute(am[1], val);
              if (am[1] === "value") child.value = val;
            }
            this.children.push(child);
          }
        },
      });
      return el;
    }

    const tabBoard = makeEl("div");
    tabBoard.setAttribute("id", "panel-board");
    const byId = { "panel-board": tabBoard };
    const postedPayloads = [];
    global.setInterval = () => 0;
    global.clearInterval = () => {};
    global.HTMLDialogElement = { prototype: { closedBy: true } };
    global.window = {
      location: { hash: "#board", search: "" },
      addEventListener() {},
      matchMedia: () => ({ matches: false }),
      setInterval: () => 0,
      clearInterval() {},
      __EOS_I18N_EN__: require("./framework/site_assets/i18n/en.json"),
      __EOS_RUNTIME__: {
        writable: true,
        csrf_token: "tok-r2",
        board_post_api: "/api/board/post",
      },
    };
    global.document = {
      documentElement: { setAttribute() {}, getAttribute: () => null, querySelector: () => null, querySelectorAll: () => [] },
      getElementById(id) {
        if (!byId[id]) {
          byId[id] = makeEl("div");
          byId[id].setAttribute("id", id);
        }
        return byId[id];
      },
      createElement(tag) { return makeEl(tag); },
      createTextNode(txt) { return { nodeType: 3, textContent: String(txt || "") }; },
      querySelector() { return null; },
      querySelectorAll() { return []; },
      addEventListener() {},
      activeElement: makeEl("body"),
      body: makeEl("body"),
      title: "",
    };
    global.FormData = function(form) {
      const rootScope = (form && form.querySelector("#boardComposeMsg")) ? form : tabBoard;
      const data = {
        to: (rootScope.querySelector("#boardComposeTo") || {}).value || "@all",
        kind: (rootScope.querySelector("#boardComposeKind") || {}).value || "note",
        reply_to: (rootScope.querySelector("#boardComposeReplyTo") || {}).value || "",
        thread_id: (rootScope.querySelector("#boardComposeThreadId") || {}).value || "",
        message: (rootScope.querySelector("#boardComposeMsg") || {}).value || "",
      };
      return { get(k) { return data[k] !== undefined ? data[k] : ""; } };
    };
    global.fetch = async (url, opts) => {
      postedPayloads.push({ url, body: JSON.parse(opts.body) });
      return { ok: true, status: 200, json: async () => ({ ok: true, entry: { id: "m-new" } }) };
    };

    const app = require(appPath);
    app.setTestSnapshot({
      meta: { repo_name: "test", repo_id: "r1", counts: {} },
      epics: [
        { id: "EPIC_A", title: "Epic Alpha" },
        { id: "EPIC_B", title: "Epic Beta" },
      ],
      items: [],
      board: {
        local_identity: { handle: "owner", role: "leader", uid: "u-1" },
        team_config: {
          mode: "multi_user",
          leader: "owner",
          members: [
            { handle: "owner", uid: "u-1", role: "leader" },
            { handle: "alice", uid: "u-2", role: "member" },
          ],
        },
        messages: [
          {
            id: "msg-1",
            ts: "2026-12-09T10:00:00Z",
            from_agent: "worker-a",
            to: "@all",
            kind: "question",
            epic: "EPIC_A",
            message: "Alpha question",
          },
          {
            id: "msg-2",
            ts: "2026-12-09T10:01:00Z",
            from_agent: "worker-b",
            to: "@all",
            kind: "question",
            epic: "EPIC_B",
            message: "Beta question",
          },
          {
            id: "msg-3",
            ts: "2026-12-09T10:02:00Z",
            from_agent: "worker-c",
            to: "@all",
            kind: "note",
            message: "Global untagged note",
          },
        ],
        presence: [],
        recently_completed: [],
        reservations: [],
        human_attention_items: [],
        moderation_queue: [],
      },
    });

    (async () => {
      // 1) Start in #all, click Reply on msg-1 (EPIC_A), then immediately click Reply on msg-2 (EPIC_B)
      app.state.roomChannel = "all";
      app.renderBoard();
      const r1 = tabBoard.querySelector('[data-board-reply-id="msg-1"]');
      const r2 = tabBoard.querySelector('[data-board-reply-id="msg-2"]');
      assert(r1 && r2, "Both msg-1 and msg-2 reply buttons must render");
      r1.click();
      assert.strictEqual(app.state.roomChannel, "EPIC_A");
      assert.strictEqual(tabBoard.querySelector('[data-room-channel="EPIC_A"]').getAttribute("aria-pressed"), "true");

      r2.click();
      assert.strictEqual(app.state.roomChannel, "EPIC_B");
      assert.strictEqual(app.state.boardReplyEpic, "EPIC_B");
      assert.strictEqual(tabBoard.querySelector('[data-room-channel="EPIC_A"]').getAttribute("aria-pressed"), "false");
      assert.strictEqual(tabBoard.querySelector('[data-room-channel="EPIC_B"]').getAttribute("aria-pressed"), "true");
      assert(tabBoard.querySelector("#boardRoomChannelNote").textContent.includes("EPIC_B"));

      tabBoard.querySelector("#boardComposeTo").value = "@all";
      tabBoard.querySelector("#boardComposeMsg").value = "Reply to Beta";
      await tabBoard.querySelector("#boardTabPostForm").dispatchEvent({ type: "submit", preventDefault() {} });
      await new Promise((r) => setTimeout(r, 10));
      assert.strictEqual(postedPayloads[0].body.epic, "EPIC_B");
      assert.strictEqual(postedPayloads[0].body.to_epic, "EPIC_B");

      // 2) Return to #all: click Reply on msg-1 (EPIC_A), then click Reply on untagged msg-3
      app.state.roomChannel = "all";
      app.renderBoard();
      tabBoard.querySelector('[data-board-reply-id="msg-1"]').click();
      assert.strictEqual(app.state.roomChannel, "EPIC_A");
      tabBoard.querySelector('[data-board-reply-id="msg-3"]').click();
      assert.strictEqual(app.state.roomChannel, "all");
      assert.strictEqual(app.state.boardReplyEpic, "");
      assert.strictEqual(tabBoard.querySelector('[data-room-channel="all"]').getAttribute("aria-pressed"), "true");
      assert.strictEqual(tabBoard.querySelector("#boardRoomChannelNote").style.display, "none");

      tabBoard.querySelector("#boardComposeTo").value = "@all";
      tabBoard.querySelector("#boardComposeMsg").value = "Untagged global reply";
      await tabBoard.querySelector("#boardTabPostForm").dispatchEvent({ type: "submit", preventDefault() {} });
      await new Promise((r) => setTimeout(r, 10));
      assert.strictEqual(postedPayloads[1].body.epic, undefined);
      assert.strictEqual(postedPayloads[1].body.to_epic, undefined);

      // 3) Return to #all: click Reply on msg-1 (EPIC_A), then click DM button [data-board-dm-human="alice"]
      app.state.roomChannel = "all";
      app.renderBoard();
      tabBoard.querySelector('[data-board-reply-id="msg-1"]').click();
      assert.strictEqual(app.state.roomChannel, "EPIC_A");
      const dmBtn = tabBoard.querySelector('[data-board-dm-human="alice"]');
      assert(dmBtn, "DM button for alice must render");
      dmBtn.click();
      assert.strictEqual(app.state.roomChannel, "all");
      assert.strictEqual(app.state.boardReplyEpic, "");
      assert.strictEqual(tabBoard.querySelector('[data-room-channel="all"]').getAttribute("aria-pressed"), "true");
      assert.strictEqual(tabBoard.querySelector("#boardRoomChannelNote").style.display, "none");

      tabBoard.querySelector("#boardComposeMsg").value = "Direct DM to Alice";
      await tabBoard.querySelector("#boardTabPostForm").dispatchEvent({ type: "submit", preventDefault() {} });
      await new Promise((r) => setTimeout(r, 10));
      assert.strictEqual(postedPayloads[2].body.to, "@alice");
      assert.strictEqual(postedPayloads[2].body.epic, undefined);
      assert.strictEqual(postedPayloads[2].body.to_epic, undefined);

      console.log("CONSECUTIVE_REPLY_DM_OK");
      process.exit(0);
    })().catch((e) => { console.error(e); process.exit(1); });
    """
    proc = subprocess.run(
        [node, "-e", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert proc.returncode == 0, f"Node test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "CONSECUTIVE_REPLY_DM_OK" in proc.stdout


# ---------------------------------------------------------------------------
# Round 2 Finding 4 (P2): TopSnapshotCache invalidates on privacy config / EPIC.md edits
# ---------------------------------------------------------------------------


def test_top_snapshot_cache_invalidates_on_privacy_policy_and_epic_md_edits(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, "top-cache-priv-repo", install_framework=True)
    ep_dir = _create_epic(repo, "EPIC_030_CAC")
    cpath = _write_card(ep_dir, "S1-01", title="Initially Public Card", status="todo")
    cpath.write_text(
        cpath.read_text(encoding="utf-8").replace("stage: S1\n", "stage: S1\ntags:\n  - secret-tag\n"),
        encoding="utf-8",
    )
    policy_path = repo / ".eos-local" / "privacy_policy.yaml"
    policy_path.parent.mkdir(parents=True, exist_ok=True)
    policy_path.write_text("force_private_tags: []\n", encoding="utf-8")
    _git(repo, "add", "specs/EPIC_030_CAC")
    _git(repo, "commit", "-m", "add public epic for cache test")

    cache = cns_top.TopSnapshotCache()
    snap1 = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 1
    assert snap1["queue_counts"]["total"] == 1

    # Cache hit when unchanged
    snap1_hit = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 1
    assert snap1_hit["queue_counts"]["total"] == 1

    # Edit .eos-local/privacy_policy.yaml -> must invalidate cache and redact S1-01
    policy_path.write_text(
        "force_private_tags:\n  - secret-tag\n",
        encoding="utf-8",
    )
    snap2 = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 2
    assert snap2["queue_counts"]["total"] == 0

    # Reset privacy_policy.yaml -> cache miss, card public again
    policy_path.write_text("force_private_tags: []\n", encoding="utf-8")
    snap3 = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 3
    assert snap3["queue_counts"]["total"] == 1

    # Edit EPIC.md to add private: true -> must invalidate cache immediately
    epic_md = ep_dir / "_eos" / "EPIC.md"
    epic_md.write_text(
        "---\nepic: EPIC_030_CAC\ntitle: EPIC_030_CAC Title\nstatus: active\nprivate: true\n---\n\n# EPIC_030_CAC\n",
        encoding="utf-8",
    )
    snap4 = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 4
    assert snap4["queue_counts"]["total"] == 0

    # Reset EPIC.md -> public again, then mark private via .eos-local/cns_local_streams.yaml
    epic_md.write_text(
        "---\nepic: EPIC_030_CAC\ntitle: EPIC_030_CAC Title\nstatus: active\n---\n\n# EPIC_030_CAC\n",
        encoding="utf-8",
    )
    snap5 = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 5
    assert snap5["queue_counts"]["total"] == 1

    local_streams_path = repo / ".eos-local" / "cns_local_streams.yaml"
    local_streams_path.write_text(
        "streams:\n  - id: priv_cac\n    private: true\n    paths:\n      - specs/EPIC_030_CAC\n",
        encoding="utf-8",
    )
    snap6 = cns_top.collect_top_snapshot(repo, cache=cache, exclude_private=True)
    assert cache.cache_misses == 6
    assert snap6["queue_counts"]["total"] == 0
