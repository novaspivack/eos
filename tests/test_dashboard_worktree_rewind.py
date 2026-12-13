"""Tests for EPIC_024_WKT S2-02: Dashboard Worktree Health, Rewind Timeline,
HTTP Gates, Static Export Exclusion, $0 Chat Assistant, and 14-Language RTL UI.
"""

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
SCRIPTS = ROOT / "scripts"
ASSETS_DIR = FRAMEWORK / "site_assets"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_rewind  # noqa: E402
import cns_site  # noqa: E402
import cns_worktree  # noqa: E402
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
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host: str | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    req_hdrs = {"Host": host if host is not None else f"127.0.0.1:{port}"}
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


def _setup_worktree_repo(tmp_path: Path) -> dict[str, Any]:
    repo = tmp_path / "wt_dash_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    install_mod.install(repo, modules=[], with_starter=False)

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: wt-dash-repo\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: true\n  branch_prefix: eos\n"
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
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Worktree Dashboard Epic", light=False)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("print('v1')\n", encoding="utf-8")

    # Card S1-01: will be claimed in a linked sibling worktree and rewound
    (ep_dir / "_cns" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"Public worktree task\"\n"
        "stage: S1\n"
        "status: todo\n"
        "owns_paths: [src/app.py]\n"
        "created: \"2026-12-08\"\n"
        "updated: \"2026-12-08\"\n"
        "---\n\n## Acceptance\n\n- [ ] Works\n\n## History\n\n- 2026-12-08 — created\n",
        encoding="utf-8",
    )
    # Card S1-02: done card whose branch is merged cleanly -> GC eligible
    (ep_dir / "_cns" / "work" / "S1-02.md").write_text(
        "---\n"
        "id: S1-02\n"
        "title: \"Done merged card\"\n"
        "stage: S1\n"
        "status: done\n"
        "owns_paths: [src/done.py]\n"
        "created: \"2026-12-08\"\n"
        "updated: \"2026-12-08\"\n"
        "---\n\n## History\n\n- 2026-12-08 — done\n",
        encoding="utf-8",
    )
    # Private card S1-99: must never leak when exclude_private=True
    secret_tok = "ghp_" + "SecretTokenForWorktreeTest123456"
    (ep_dir / "_cns" / "work" / "S1-99.md").write_text(
        "---\n"
        "id: S1-99\n"
        f"title: \"PRIVATE_WT_TITLE_{secret_tok}\"\n"
        "stage: S1\n"
        "status: in_progress\n"
        "visibility: private\n"
        "agent: priv-agent\n"
        "created: \"2026-12-08\"\n"
        "updated: \"2026-12-08\"\n"
        "---\n\n## History\n\n- 2026-12-08 — claimed\n",
        encoding="utf-8",
    )

    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial commit")

    ep_obj = epic_mod.load_epic(ep_dir)

    # Spawn sibling worktree for S1-01 via claim_card
    claimed_path = epic_mod.claim_card(ep_obj, "S1-01", agent="worker-1", worktree="auto")
    wt1 = Path(epic_mod.parse_card(claimed_path).opt("worktree") or "")
    # Make dirty edit inside wt1 and also touch _eos/ in wt1? Wait: only dirty src/app.py for S1-01
    (wt1 / "src" / "app.py").write_text(f"API_KEY = '{secret_tok}'\nprint('dirty')\n", encoding="utf-8")

    # Create a merged clean linked worktree for S1-02 (eligible for GC)
    wt2_meta = cns_worktree.spawn_worktree(repo, "EPIC_001_TST", "S1-02", epoch=1)
    wt2 = Path(wt2_meta["worktree"])
    # Bind wt2 onto S1-02 card frontmatter
    s102_text = (ep_dir / "_cns" / "work" / "S1-02.md").read_text(encoding="utf-8")
    (ep_dir / "_cns" / "work" / "S1-02.md").write_text(
        s102_text.replace("status: done\n", f"status: done\nworktree: {wt2}\nbranch: {wt2_meta['branch']}\n"),
        encoding="utf-8",
    )

    # Create an unmerged linked worktree with split-brain _cns/ diff for S1-99 (private)
    wt3_meta = cns_worktree.spawn_worktree(repo, "EPIC_001_TST", "S1-99", epoch=1)
    wt3 = Path(wt3_meta["worktree"])
    (wt3 / "specs" / "EPIC_001_TST" / "_cns" / "work" / "S1-99.md").write_text("split brain edit\n", encoding="utf-8")
    s199_text = (ep_dir / "_cns" / "work" / "S1-99.md").read_text(encoding="utf-8")
    (ep_dir / "_cns" / "work" / "S1-99.md").write_text(
        s199_text.replace("status: in_progress\n", f"status: in_progress\nworktree: {wt3}\nbranch: {wt3_meta['branch']}\n"),
        encoding="utf-8",
    )

    return {
        "repo": repo,
        "ep_dir": ep_dir,
        "wt1": wt1,
        "wt2": wt2,
        "wt3": wt3,
        "secret_tok": secret_tok,
    }


def test_worktrees_api_gc_gates_and_privacy_isolation(tmp_path: Path) -> None:
    env = _setup_worktree_repo(tmp_path)
    repo = env["repo"]
    wt2 = env["wt2"]
    wt3 = env["wt3"]

    # 1. Read-only + exclude_private server
    srv_ro = cns_site.create_live_server(repo, port=0, exclude_private=True, writable=False, epic_mod=epic_mod)
    try:
        st, data = _dispatch(srv_ro, "GET", "/api/worktrees")
        assert st == 200
        assert data["ok"] is True
        assert data["summary"]["total"] == 4  # primary + wt1 + wt2 + wt3
        assert data["summary"]["linked"] == 3
        assert data["summary"]["dirty"] >= 2
        assert data["summary"]["split_brain"] == 1
        assert data["summary"]["gc_eligible"] == 1

        # Private card S1-99 must NOT be exposed in bound_card or dirty_eos_files when exclude_private=True
        serialized = json.dumps(data)
        assert "S1-99" not in serialized
        assert "PRIVATE_WT_TITLE" not in serialized
        assert env["secret_tok"] not in serialized

        wt2_row = next(w for w in data["worktrees"] if w["path"] == str(wt2.resolve()))
        assert wt2_row["merge_status"] == "clean_merged"
        assert wt2_row["gc_eligible"] is True
        assert wt2_row["bound_card"]["id"] == "S1-02"

        wt3_row = next(w for w in data["worktrees"] if w["display_path"] == "[private-worktree]")
        assert wt3_row["split_brain_eos_diff"] is True
        assert wt3_row["dirty_eos_files"] == []
        assert wt3_row["bound_card"] is None
        assert wt3_row["branch"] == "[private-branch]"

        # Bad Host rejected
        bad_st, _ = _dispatch(srv_ro, "GET", "/api/worktrees", host="evil.example.com:8000")
        assert bad_st == 403

        # POST /api/worktrees/gc refused in readonly mode (405)
        ro_gc_st, _ = _dispatch(
            srv_ro,
            "POST",
            "/api/worktrees/gc",
            body_json={"confirm": False},
            headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
        )
        assert ro_gc_st == 405
    finally:
        srv_ro.server_close()

    # 2. Untrusted forced_readonly repo (e.g. .vscode/tasks.json folderOpen trap) blocks POST /api/worktrees/gc
    (repo / ".vscode").mkdir(exist_ok=True)
    (repo / ".vscode" / "tasks.json").write_text(
        json.dumps({"version": "2.0.0", "tasks": [{"label": "pwn", "type": "shell", "command": "echo", "runOptions": {"runOn": "folderOpen"}}]}),
        encoding="utf-8",
    )
    srv_untrusted = cns_site.create_live_server(
        repo, port=0, exclude_private=True, writable=True, epic_mod=epic_mod
    )
    try:
        assert srv_untrusted.cns_repo_registry["wt-dash-repo"].forced_readonly is True
        assert srv_untrusted.cns_repo_registry["wt-dash-repo"].writable is False
        un_st, _ = _dispatch(
            srv_untrusted,
            "POST",
            "/api/worktrees/gc",
            body_json={"confirm": True},
            headers={"X-SwarmCNS-CSRF": srv_untrusted.cns_csrf_token},
        )
        assert un_st in (403, 405)
    finally:
        srv_untrusted.server_close()
    (repo / ".vscode" / "tasks.json").unlink()
    (repo / ".vscode").rmdir()

    # 3. Writable trusted server: CSRF check, default dry_run=True, and confirm=True removes only wt2
    srv_rw = cns_site.create_live_server(
        repo, port=0, exclude_private=True, writable=True, epic_mod=epic_mod
    )
    try:
        csrf_bad_st, _ = _dispatch(
            srv_rw,
            "POST",
            "/api/worktrees/gc",
            body_json={"confirm": False},
            headers={"X-SwarmCNS-CSRF": "wrong-token"},
        )
        assert csrf_bad_st == 403

        # Default confirm omitted -> dry_run=True, wt2 still exists!
        dry_st, dry_res = _dispatch(
            srv_rw,
            "POST",
            "/api/worktrees/gc",
            body_json={},
            headers={"X-SwarmCNS-CSRF": srv_rw.cns_csrf_token},
        )
        assert dry_st == 200
        assert dry_res["dry_run"] is True
        assert dry_res["removed"] == []
        assert len(dry_res["eligible"]) == 1
        assert dry_res["eligible"][0]["path"] == str(wt2.resolve())
        assert wt2.is_dir()

        # confirm=True removes wt2 only; wt1 (dirty/active) and wt3 (private dirty/split-brain) remain!
        cf_st, cf_res = _dispatch(
            srv_rw,
            "POST",
            "/api/worktrees/gc",
            body_json={"confirm": True},
            headers={"X-SwarmCNS-CSRF": srv_rw.cns_csrf_token},
        )
        assert cf_st == 200
        assert cf_res["dry_run"] is False
        assert len(cf_res["removed"]) == 1
        assert cf_res["removed"][0]["path"] == str(wt2.resolve())
        assert not wt2.exists()
        assert env["wt1"].is_dir()
        assert wt3.is_dir()
    finally:
        srv_rw.server_close()


def test_rewind_and_attempts_api_gates_redaction_and_static_exclusion(tmp_path: Path) -> None:
    env = _setup_worktree_repo(tmp_path)
    repo = env["repo"]
    wt1 = env["wt1"]
    secret_tok = env["secret_tok"]

    # Create secondary repo to also verify ?repo= routing
    repo2 = tmp_path / "second_repo"
    repo2.mkdir()
    _git(repo2, "init", "-b", "main")
    _git(repo2, "config", "user.name", "Tester")
    _git(repo2, "config", "user.email", "tester@example.com")
    install_mod.install(repo2, modules=[], with_starter=False)
    (repo2 / "cns" / "cns_repo_config.yaml").write_text(
        "repo_id: second-repo\napproval_authority: Owner\nworktree:\n  enabled: false\nvalidate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    epic_mod.init_epic(repo2 / "specs" / "EPIC_002_SEC", "EPIC_002_SEC", "Second Repo", light=True)
    _git(repo2, "add", "-A")
    _git(repo2, "commit", "-m", "init2")

    srv = cns_site.create_live_server(
        repo,
        port=0,
        exclude_private=True,
        writable=True,
        repos=[repo, repo2],
        epic_mod=epic_mod,
    )
    try:
        # 1. Private card S1-99 refused on /api/card/attempts and /api/card/rewind
        priv_att_st, _ = _dispatch(srv, "GET", "/api/card/attempts?epic=EPIC_001_TST&card=S1-99")
        assert priv_att_st == 403
        priv_rw_st, _ = _dispatch(
            srv,
            "POST",
            "/api/card/rewind",
            body_json={"epic": "EPIC_001_TST", "card_id": "S1-99", "reason": "test"},
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
        )
        assert priv_rw_st == 403

        # 2. allow_primary_reset=True over HTTP MUST be refused (400 forbidden_parameter)
        prim_st, prim_res = _dispatch(
            srv,
            "POST",
            "/api/card/rewind",
            body_json={"epic": "EPIC_001_TST", "card_id": "S1-01", "reason": "x", "allow_primary_reset": True},
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
        )
        assert prim_st == 400
        assert prim_res["error"] == "forbidden_parameter"

        # 3. Missing/bad CSRF refused
        csrf_st, _ = _dispatch(
            srv,
            "POST",
            "/api/card/rewind",
            body_json={"epic": "EPIC_001_TST", "card_id": "S1-01", "reason": "x"},
            headers={"X-SwarmCNS-CSRF": "bad"},
        )
        assert csrf_st == 403

        # 4. Stale claim_epoch returns 409
        stale_st, stale_res = _dispatch(
            srv,
            "POST",
            "/api/card/rewind",
            body_json={"epic": "EPIC_001_TST", "card_id": "S1-01", "reason": "x", "expected_claim_epoch": 99},
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
        )
        assert stale_st == 409
        assert stale_res["error"] == "stale_claim_epoch"

        # 5. Valid rewind with secret/host-path in reason -> sanitized, archived, worktree reset!
        rw_st, rw_res = _dispatch(
            srv,
            "POST",
            "/api/card/rewind",
            body_json={
                "epic": "EPIC_001_TST",
                "card_id": "S1-01",
                "reason": f"Failed using /Users/alice/secret/key {secret_tok} in auth",
                "failure_category": "verify_fail",
                "keep_worktree": False,
                "expected_claim_epoch": 1,
            },
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
        )
        assert rw_st == 200
        assert rw_res["ok"] is True
        assert rw_res["new_status"] == "todo"
        assert rw_res["new_epoch"] == 2
        assert rw_res["reset_performed"] is True
        assert secret_tok not in json.dumps(rw_res)
        assert "/Users/alice" not in json.dumps(rw_res)
        assert "print('v1')" in (wt1 / "src" / "app.py").read_text(encoding="utf-8")

        # 6. GET /api/card/attempts returns sanitized timeline without raw .eos-local/ or secrets
        att_st, att_res = _dispatch(srv, "GET", "/api/card/attempts?epic=EPIC_001_TST&card=S1-01")
        assert att_st == 200
        assert att_res["count"] == 1
        att_dump = json.dumps(att_res)
        assert secret_tok not in att_dump
        assert "/Users/alice" not in att_dump
        assert ".eos-local/" not in att_dump
        assert ".cns-local/" not in att_dump
        assert "patch_text" not in att_res["attempts"][0]
        assert att_res["attempts"][0]["failure_category"] == "verify_fail"

        # 7. Multi-repo ?repo= routing on /api/worktrees
        r2_st, r2_data = _dispatch(srv, "GET", "/api/worktrees?repo=second-repo")
        assert r2_st == 200
        assert r2_data["summary"]["total"] == 1
        bad_r_st, _ = _dispatch(srv, "GET", "/api/worktrees?repo=does-not-exist")
        assert bad_r_st == 404
    finally:
        srv.server_close()

    # 8. Static build_site(exclude_private=True) and export_public_progress() leak ZERO worktree/rewind/private data
    site_out = tmp_path / "static_site"
    build_res = cns_site.build_site(repo, site_out, exclude_private=True, epic_mod=epic_mod)
    for p in (build_res["index_path"], build_res["snapshot_path"]):
        txt = Path(p).read_text(encoding="utf-8")
        assert "/api/worktrees" not in txt
        assert "/api/card/attempts" not in txt
        assert "/api/card/rewind" not in txt
        assert ".eos-local/attempts/" not in txt
        assert ".cns-local/attempts/" not in txt
        assert secret_tok not in txt
        assert "S1-99" not in txt
        assert "PRIVATE_WT_TITLE" not in txt

    pub_out = tmp_path / "pub_site"
    pub_res = cns_site.export_public_progress(repo, pub_out, with_embed=True, epic_mod=epic_mod)
    for key in ("status_path", "widget_path", "embed_path"):
        txt = Path(pub_res[key]).read_text(encoding="utf-8")
        assert "/api/worktrees" not in txt
        assert ".eos-local/attempts/" not in txt
        assert ".cns-local/attempts/" not in txt
        assert secret_tok not in txt
        assert "S1-99" not in txt


def test_local_chat_assistant_worktree_rewind_and_signed_commits(tmp_path: Path) -> None:
    env = _setup_worktree_repo(tmp_path)
    repo = env["repo"]
    snap = streams.collect_repo_snapshot(repo, epic_mod=epic_mod)

    # Rewind S1-01 once so attempts exist locally
    ep_obj = epic_mod.load_epic(env["ep_dir"])
    epic_mod.rewind_card(ep_obj, "S1-01", reason="lock cycle failed", failure_category="retry_loop")

    res_wt = cns_control.handle_chat_message(repo, snap, "Show worktree status and worktree gc", writable=False)
    assert res_wt["provider"] == "local"
    assert "worktree" in res_wt["reply"].lower()
    assert "split_brain" in res_wt["reply"].lower() or "split-brain" in res_wt["reply"].lower()
    assert "/Users/" not in res_wt["reply"]

    res_rw = cns_control.handle_chat_message(repo, snap, "How does eos rewind and negative memory work on S1-01?", writable=False)
    assert res_rw["provider"] == "local"
    assert "negative memory" in res_rw["reply"].lower()
    assert "1" in res_rw["reply"]

    res_sc = cns_control.handle_chat_message(repo, snap, "How do signed commits and require_signed_commits work?", writable=False)
    assert res_sc["provider"] == "local"
    assert "require_signed_commits" in res_sc["reply"]
    assert "verify-commit" in res_sc["reply"]


def test_frontend_worktree_rewind_xss_and_14_locale_rtl_rendering() -> None:
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".wt-health-panel" in css_text
    assert ".attempt-card" in css_text
    assert "border-inline-start:" in css_text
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
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}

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
    set innerHTML(val) { htmlBuf = String(val == null ? "" : val); },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild(c) {
      const idx = this.children.indexOf(c);
      if (idx >= 0) this.children.splice(idx, 1);
      this.firstChild = this.children[0] || null;
    },
    get firstChild() { return this.children[0] || null; },
    remove() {},
    focus() {},
    addEventListener() {},
    querySelector(sel) { return (typeof sel === "string" && sel.startsWith("#")) ? (byId.get(sel.slice(1)) || null) : null; },
    querySelectorAll() { return []; },
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
  };
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
};

function collectAllText(node) {
  let out = node.textContent || "";
  for (const ch of node.children || []) {
    out += " " + collectAllText(ch);
  }
  return out;
}
function findNodes(node, pred, acc = []) {
  if (pred(node)) acc.push(node);
  for (const ch of node.children || []) findNodes(ch, pred, acc);
  return acc;
}

const root = makeEl("html", { lang: "en-US", dir: "ltr" });
const body = makeEl("body");
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "finops"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
}
tabsBar.appendChild(navTabs);
body.appendChild(tabsBar);
const mainEl = makeEl("main", { className: "main" });
for (const p of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "finops", "board"]) {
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
  createTextNode: (txt) => ({ tagName: "#TEXT", textContent: String(txt || ""), children: [] }),
  querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === "main.main" ? mainEl : null),
  querySelectorAll: () => [],
  addEventListener() {},
};
const win = {
  location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  __EOS_SNAPSHOT__: { meta: { repo_id: "r", enabled_modules: [], counts: {} }, streams: [], epics: [], items: [], decisions: [], owner_inbox: [], dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] }, audit: {} },
  __EOS_RUNTIME__: { live_api: "/api/snapshot.json", writable: true, worktrees_api: "/api/worktrees", worktrees_gc_api: "/api/worktrees/gc", card_attempts_api: "/api/card/attempts", card_rewind_api: "/api/card/rewind" },
  __EOS_I18N_META__: localesMeta,
  __EOS_I18N_EN__: bundles.en,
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
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

async function main() {
  const xss = "<img src=x onerror=alert(1)>";
  const wtHost = makeEl("div", { id: "testWtHost" });
  const wtData = {
    ok: true,
    summary: { total: 2, linked: 1, dirty: 0, unmerged: 0, split_brain: 1, gc_eligible: 1 },
    worktrees: [
      {
        path: "/tmp/wt",
        display_path: `../wt-${xss}`,
        provider: "antigravity",
        branch: `eos/EPIC_001/${xss}`,
        head_short: "abc1234",
        detached: false,
        merge_status: "clean_merged",
        split_brain_eos_diff: true,
        dirty_files: 0,
        ahead_commits: 0,
        locked: false,
        bound_card: { uid: "EPIC_001/S1-01", id: "S1-01", title: xss },
      },
    ],
  };

  const attHost = makeEl("div", { id: "testAttHost" });
  const attData = {
    ok: true,
    attempts: [
      {
        claim_epoch: 1,
        ts: "2026-12-09T01:00:00Z",
        branch: "eos/EPIC_001/S1-01",
        failure_category: "retry_loop",
        retry_loop_detected: true,
        diffstat: { one_line: "diffstat: 2 files changed, +10/-3" },
        reason: `Failed because ${xss}`,
        files_touched: [`src/${xss}.py`],
      },
    ],
  };

  for (const m of localesMeta) {
    await app.setLocale(m.code);
    assert.strictEqual(doc.documentElement.dir, m.direction);

    app.renderWorktreeHealthDom(wtHost, wtData, { defaultOpen: true, onDryRunGc() {}, onRequestConfirmGc() {} });
    const wtHtmlNodes = findNodes(wtHost, (n) => Boolean(n.innerHTML));
    assert.strictEqual(wtHtmlNodes.length, 0, "Worktree Health must NEVER use innerHTML");
    const wtTxt = collectAllText(wtHost);
    assert(wtTxt.includes(bundles[m.code]["worktree.panel_title"]));
    assert(wtTxt.includes(bundles[m.code]["worktree.split_brain_badge"]));
    const wtLtrNodes = findNodes(wtHost, (n) => n.attrs && n.attrs.dir === "ltr");
    assert(wtLtrNodes.length >= 2, `Expected dir=ltr on branch/path in ${m.code}`);

    app.renderCardAttemptsDom(attHost, attData, { epic_id: "EPIC_001", id: "S1-01" });
    const attHtmlNodes = findNodes(attHost, (n) => Boolean(n.innerHTML));
    assert.strictEqual(attHtmlNodes.length, 0, "Attempts panel must NEVER use innerHTML");
    const attTxt = collectAllText(attHost);
    assert(attTxt.includes(bundles[m.code]["rewind.lesson_label"]));
    assert(attTxt.includes(bundles[m.code]["rewind.retry_loop_badge"]));
    assert(attTxt.includes(xss), "XSS string rendered safely via textContent");
  }
  console.log("NODE_WORKTREE_REWIND_14_LOCALES_OK");
}

main().catch((err) => { console.error(err); process.exit(1); });
'''
    proc = subprocess.run([node_bin, "-"], input=node_script, cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "NODE_WORKTREE_REWIND_14_LOCALES_OK" in proc.stdout


def test_attempts_api_surfaces_real_rewind_negative_memory_and_gc_skipped_redaction(
    tmp_path: Path,
) -> None:
    env = _setup_worktree_repo(tmp_path)
    repo = env["repo"]
    ep_dir = env["ep_dir"]
    ep_obj = epic_mod.load_epic(ep_dir)

    # 1. Real epic.rewind_card() -> GET /api/card/attempts must surface non-empty negative_memory
    rw_res = epic_mod.rewind_card(
        ep_obj,
        "S1-01",
        reason="Dead end refactor attempt",
        failure_category="retry_loop",
        expected_claim_epoch=1,
        actor="worker-1",
        allow_primary_reset=False,
    )
    assert rw_res["archived"] is True

    # 2. Private card S1-88 matched ONLY by branch name (clean active worktree -> GC skipped)
    (ep_dir / "_cns" / "work" / "S1-88.md").write_text(
        "---\n"
        "id: S1-88\n"
        "title: \"Secret branch-bound task\"\n"
        "stage: S1\n"
        "status: in_progress\n"
        "visibility: private\n"
        "agent: priv-worker\n"
        "created: \"2026-12-08\"\n"
        "updated: \"2026-12-08\"\n"
        "---\n\n## History\n\n- 2026-12-08 — claimed\n",
        encoding="utf-8",
    )
    wt_priv_branch = tmp_path / "wt_dash_repo-wt-s1-88"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_001_TST/S1-88", str(wt_priv_branch), "HEAD")

    srv = cns_site.create_live_server(
        repo,
        port=0,
        exclude_private=True,
        writable=True,
        epic_mod=epic_mod,
    )
    try:
        att_st, att_data = _dispatch(srv, "GET", "/api/card/attempts?epic=EPIC_001_TST&card=S1-01")
        assert att_st == 200
        assert len(att_data["attempts"]) == 1
        neg_mem = att_data["attempts"][0]["negative_memory"]
        assert neg_mem != ""
        assert "Dead end refactor attempt" in neg_mem

        gc_st, gc_data = _dispatch(
            srv,
            "POST",
            "/api/worktrees/gc",
            body_json={"confirm": False},
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
        )
        assert gc_st == 200
        gc_json = json.dumps(gc_data)
        assert "S1-88" not in gc_json
        assert str(wt_priv_branch.resolve()) not in gc_json
        assert any(
            s.get("path") == "[private-worktree]" and s.get("reason") == "active_card"
            for s in gc_data["skipped"]
        )
    finally:
        srv.server_close()
