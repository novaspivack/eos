"""Regression & integration tests for EOS v1.7.0 Dashboard Autopilot APIs, UI, 14-locale RTL i18n, and $0 Assistant (S2-03)."""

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
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_device  # noqa: E402
import cns_reflex  # noqa: E402
import cns_site  # noqa: E402
import cns_skills  # noqa: E402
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


def _create_epic(repo: Path, epic_id: str, *, rel_parent: str = "epics", private_epic_md: bool = False) -> Path:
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


def _extract_runtime_from_html(html_text: str) -> dict[str, Any]:
    m = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_text, re.DOTALL)
    assert m, "__EOS_RUNTIME__ missing from HTML"
    return json.loads(m.group(1))


def _run_node(script: str) -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available")
    proc = subprocess.run(
        [node_bin, "-e", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node exited {proc.returncode}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


def test_autopilot_status_api_privacy_and_multirepo(tmp_path: Path) -> None:
    repo_a = _init_git_repo(tmp_path, "ap-repo-a")
    repo_b = _init_git_repo(tmp_path, "ap-repo-b")
    _create_epic(repo_a, "EPIC_001_PUB")
    _create_epic(repo_a, "EPIC_002_PRV", rel_parent="private-epics", private_epic_md=True)
    _create_epic(repo_b, "EPIC_003_BETA")

    # Seed public + private agent presence
    cns_board.record_presence(
        repo_a,
        agent="worker-pub",
        role="worker",
        epic="EPIC_001_PUB",
        card="S1-01",
        profile="engineer",
        runner="codex",
        budget_band="amber",
        pid=12345,
        pgid=12345,
        managed_by_autopilot=True,
    )
    cns_board.record_presence(
        repo_a,
        agent="worker-priv",
        role="worker",
        epic="EPIC_002_PRV",
        card="S1-02",
        profile="basic",
        runner="claude",
        budget_band="green",
        pid=23456,
        pgid=23456,
        managed_by_autopilot=True,
    )
    cns_board.record_presence(
        repo_b,
        agent="worker-beta",
        role="worker",
        epic="EPIC_003_BETA",
        card="S1-01",
        profile="basic",
        runner="gemini",
        budget_band="green",
    )

    # Seed ResultsLedger public win & private loss
    ledger_a = cns_autopilot_kernel.ResultsLedger(repo_a)
    ledger_a.record_outcome("win", card_uid="EPIC_001_PUB/S1-01", summary="Public verified win", is_private=False)
    ledger_a.record_outcome("loss", card_uid="EPIC_002_PRV/S1-02", summary="SECRET_PRIVATE_LEDGER", is_private=True)

    # Seed Observations & Admitted Skills (public + private)
    pub_obs = cns_skills.record_observation(
        repo_a,
        "Run targeted pytest first before full suite.",
        name="fast-pytest-skill",
        source_card_uid="EPIC_001_PUB/S1-01",
        epic_id="EPIC_001_PUB",
        is_private=False,
    )
    cns_skills.admit_skill(
        repo_a,
        pub_obs["observation_id"],
        verify_receipt_ok=True,
        bakeoff_delta=1.0,
        human_approved=True,
        admitted_by="owner",
    )
    cns_skills.record_observation(
        repo_a,
        "SECRET_PRIVATE_SKILL_NOTE",
        name="secret-priv-obs",
        source_card_uid="EPIC_002_PRV/S1-02",
        epic_id="EPIC_002_PRV",
        is_private=True,
    )

    # Seed Reflex status evaluation
    cns_reflex.evaluate_reflexes(
        repo_a,
        event_overrides=[{"event_type": "addressed", "target_key": "EPIC_001_PUB/S1-01", "hop_key": "h1"}],
        dry_run=False,
    )

    srv_pub = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        writable=False,
        exclude_private=True,
        repos=[repo_a, repo_b],
        epic_mod=epic_mod,
    )
    try:
        # Host / Origin / unknown-repo enforcement
        st_host, _ = _dispatch(srv_pub, "GET", "/api/autopilot/status", headers={"Host": "evil.example.com"})
        assert st_host == 403
        st_unk, body_unk = _dispatch(srv_pub, "GET", "/api/autopilot/status?repo=nonexistent")
        assert st_unk == 404 and body_unk["error"] == "unknown_repo"

        st_a, body_a = _dispatch(srv_pub, "GET", "/api/autopilot/status")
        assert st_a == 200
        assert body_a["ok"] is True
        assert body_a["repo_id"] == "ap-repo-a"
        assert body_a["exclude_private"] is True
        for key in ("kill_switch", "budget", "agents", "reflex", "skills", "ledger", "profiles"):
            assert key in body_a
        assert "path" not in body_a["kill_switch"]

        # Private agents, private ledger entries, and private skills must be excluded
        agent_names = [a["agent"] for a in body_a["agents"]]
        assert "worker-pub" in agent_names
        assert "worker-priv" not in agent_names
        for a in body_a["agents"]:
            assert "worktree" not in a

        serialized_a = json.dumps(body_a)
        assert "SECRET_PRIVATE_LEDGER" not in serialized_a
        assert "SECRET_PRIVATE_SKILL_NOTE" not in serialized_a
        assert body_a["ledger"]["total_wins"] == 1
        assert body_a["ledger"]["total_losses"] == 0
        assert body_a["skills"]["admitted_count"] == 1
        assert body_a["skills"]["verified_count"] == 1
        assert len(body_a["profiles"]) >= 2

        # ?repo=ap-repo-b resolves repo_b cleanly
        st_b, body_b = _dispatch(srv_pub, "GET", "/api/autopilot/status?repo=ap-repo-b")
        assert st_b == 200
        assert body_b["repo_id"] == "ap-repo-b"
        assert [a["agent"] for a in body_b["agents"]] == ["worker-beta"]
    finally:
        srv_pub.server_close()

    # exclude_private=False exposes private records locally
    srv_priv = cns_site.create_live_server(repo_a, host="127.0.0.1", port=0, writable=False, exclude_private=False, epic_mod=epic_mod)
    try:
        st_p, body_p = _dispatch(srv_priv, "GET", "/api/autopilot/status")
        assert st_p == 200
        assert "worker-priv" in [a["agent"] for a in body_p["agents"]]
        assert body_p["ledger"]["total_losses"] == 1
    finally:
        srv_priv.server_close()


def test_autopilot_kill_switch_post_security_and_lifecycle(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "ks-repo")
    repo_ro = _init_git_repo(tmp_path, "ks-ro")
    _create_epic(repo, "EPIC_010_KS")

    # Read-only server must expose autopilot_status_api but NOT autopilot_kill_switch_api, and reject POST with 405
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, exclude_private=True, epic_mod=epic_mod)
    try:
        _, ro_html = _dispatch(srv_ro, "GET", "/")
        ro_rt = _extract_runtime_from_html(ro_html)
        assert ro_rt["autopilot_status_api"] == "/api/autopilot/status"
        assert ro_rt["autopilot_kill_switch_api"] is None

        st_ro, _ = _dispatch(srv_ro, "POST", "/api/autopilot/kill-switch", body_json={"action": "trigger", "reason": "test"})
        assert st_ro == 405
    finally:
        srv_ro.server_close()

    # Writable server (multi-repo with writable=[repo.name] so repo_ro stays read-only)
    srv = cns_site.create_live_server(
        repo,
        host="127.0.0.1",
        port=0,
        writable=True,
        writable_repos=["ks-repo"],
        exclude_private=True,
        repos=[repo, repo_ro],
        epic_mod=epic_mod,
    )
    try:
        _, html_doc = _dispatch(srv, "GET", "/")
        rt = _extract_runtime_from_html(html_doc)
        csrf = rt["csrf_token"]
        assert rt["autopilot_status_api"] == "/api/repos/ks-repo/autopilot/status"
        assert rt["autopilot_kill_switch_api"] == "/api/repos/ks-repo/autopilot/kill-switch"

        # 1. Host rejection -> 403
        st_bad_host, _ = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch",
            body_json={"action": "trigger", "reason": "x"},
            headers={"Host": "attacker.example", "X-SwarmCNS-CSRF": csrf},
        )
        assert st_bad_host == 403

        # 2. CSRF rejection -> 403
        st_nocsrf, _ = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch",
            body_json={"action": "trigger", "reason": "x"},
        )
        assert st_nocsrf == 403

        # 3. Cross-origin Origin rejection -> 403
        st_origin, _ = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch",
            body_json={"action": "trigger", "reason": "x"},
            headers={"X-SwarmCNS-CSRF": csrf, "Origin": "https://evil.example"},
        )
        assert st_origin == 403

        # 4. Read-only repo rejection -> 405
        st_ro_target, _ = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch?repo=ks-ro",
            body_json={"action": "trigger", "reason": "x"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_ro_target == 405

        # 5. Unknown repo -> 404
        st_unk, _ = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch?repo=missing-repo",
            body_json={"action": "trigger", "reason": "x"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_unk == 404

        # 6. Invalid action -> 400
        st_bad_act, _ = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch",
            body_json={"action": "nuke"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_bad_act == 400

        # 7. Valid trigger -> 200, kill_switch active, board paused, budget hard_halt
        st_trig, body_trig = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch",
            body_json={"action": "trigger", "reason": "Runaway spend alert", "grace_seconds": 0.1},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_trig == 200
        assert body_trig["ok"] is True
        assert body_trig["action"] == "trigger"
        assert body_trig["kill_switch"]["active"] is True
        assert body_trig["kill_switch"]["reason"] == "Runaway spend alert"
        assert body_trig["status"]["budget"]["kill_switch_active"] is True
        assert body_trig["status"]["budget"]["action"] == "hard_halt"
        assert body_trig["status"]["budget"]["reason"] == "kill_switch_active"
        assert cns_board.get_kill_switch_state(repo)["active"] is True

        # 8. Valid clear -> 200, kill_switch inactive
        st_clr, body_clr = _dispatch(
            srv,
            "POST",
            "/api/autopilot/kill-switch",
            body_json={"action": "clear", "reason": "Reviewed and safe"},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert st_clr == 200
        assert body_clr["ok"] is True
        assert body_clr["action"] == "clear"
        assert body_clr["kill_switch"]["active"] is False
        assert body_clr["kill_switch"]["clear_reason"] == "Reviewed and safe"
        assert cns_board.get_kill_switch_state(repo)["active"] is False
    finally:
        srv.server_close()


def test_autopilot_static_and_public_export_redaction(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "static-ap-repo")
    _create_epic(repo, "EPIC_020_ST")

    cns_board.trigger_kill_switch(repo, actor="owner", reason="AUTOPILOT_CANARY_REASON", grace_seconds=0.05, terminate_processes=False)
    cns_board.clear_kill_switch(repo, actor="owner", reason="KS_SECRET_CANARY")
    cns_autopilot_kernel.ResultsLedger(repo).record_outcome("win", card_uid="EPIC_020_ST/S1-01", summary="LEDGER_CANARY_ENTRY")
    obs = cns_skills.record_observation(repo, "SKILL_SECRET_CANARY", name="canary-skill", is_private=False)
    cns_skills.admit_skill(repo, obs["observation_id"], verify_receipt_ok=True, bakeoff_delta=1.0, human_approved=True, admitted_by="owner")

    static_out = tmp_path / "static_site"
    built = cns_site.build_site(repo, static_out, exclude_private=True, epic_mod=epic_mod)
    static_html = built["index_path"].read_text(encoding="utf-8")
    static_snap = built["snapshot_path"].read_text(encoding="utf-8")

    pub_out = tmp_path / "pub_site"
    pub = cns_site.export_public_progress(repo, pub_out, epic_mod=epic_mod)
    pub_json = pub["status_path"].read_text(encoding="utf-8")

    for forbidden_static in ("KS_SECRET_CANARY", "LEDGER_CANARY_ENTRY", "SKILL_SECRET_CANARY", "canary-skill", "/api/autopilot"):
        assert forbidden_static not in static_html
        assert forbidden_static not in static_snap
    for forbidden_pub in ("AUTOPILOT_CANARY_REASON", "KS_SECRET_CANARY", "LEDGER_CANARY_ENTRY", "SKILL_SECRET_CANARY", "canary-skill", "/api/autopilot"):
        assert forbidden_pub not in pub_json

    static_rt = _extract_runtime_from_html(static_html)
    assert static_rt["autopilot_status_api"] is None
    assert static_rt["autopilot_kill_switch_api"] is None


def test_autopilot_i18n_14_locales_and_rtl_css() -> None:
    locales_meta = json.loads((I18N_DIR / "locales.json").read_text(encoding="utf-8"))
    codes = [m["code"] for m in locales_meta]
    assert len(codes) == 14

    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    ap_keys = [k for k in en_cat if k == "modules.autopilot" or k.startswith("autopilot.")]
    assert len(ap_keys) >= 60

    for code in codes:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        for k in ap_keys:
            assert k in cat and isinstance(cat[k], str) and cat[k].strip(), f"Missing/empty {k!r} in {code}.json"

    zh_cat = json.loads((I18N_DIR / "zh.json").read_text(encoding="utf-8"))
    zhtw_cat = json.loads((I18N_DIR / "zh-TW.json").read_text(encoding="utf-8"))
    diff = sum(1 for k in ap_keys if zh_cat[k] != zhtw_cat[k])
    assert diff >= int(len(ap_keys) * 0.70)

    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    assert not re.search(r'fetch\(\s*["\']/api/', js_text), "Hardcoded /api/ fetch found in app.js"

    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    ap_css_start = css_text.index("/* v1.7.0 Autopilot & Safety Kernel Control Panel")
    ap_css = css_text[ap_css_start:]
    for bad_dir_prop in ("margin-left:", "margin-right:", "padding-left:", "padding-right:", "border-left:", "border-right:"):
        assert bad_dir_prop not in ap_css, f"Non-RTL logical property {bad_dir_prop!r} in Autopilot CSS"


def test_autopilot_frontend_node_dom_rendering_and_xss_and_repo_reset() -> None:
    out = _run_node(
        """
        const fs = require("fs");
        const vm = require("vm");
        const assert = require("assert");

        const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
        const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
        const arCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/ar.json", "utf8"));
        const bundles = { en: enCatalog, ar: arCatalog };

        const byId = new Map();
        const makeEl = (tag, id = "") => {
          const el = {
            tagName: tag.toUpperCase(),
            id,
            className: "",
            hidden: false,
            textContent: "",
            innerHTML: "",
            attrs: {},
            dataset: {},
            style: {},
            children: [],
            classList: {
              add: (...c) => { el.className = Array.from(new Set([...el.className.split(/\\s+/).filter(Boolean), ...c])).join(" "); },
              remove: (...c) => { el.className = el.className.split(/\\s+/).filter((x) => x && !c.includes(x)).join(" "); },
              toggle: () => {},
              contains: () => false,
            },
            setAttribute(k, v) { this.attrs[k] = String(v); },
            getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
            appendChild(c) { c.parentNode = this; this.children.push(c); return c; },
            insertBefore(c) { c.parentNode = this; this.children.push(c); return c; },
            remove() { if (this.id) byId.delete(this.id); },
            addEventListener() {},
            focus() {},
            scrollIntoView() {},
            closest() { return null; },
            querySelector() { return makeEl("div"); },
            querySelectorAll() { return []; },
          };
          if (id) byId.set(id, el);
          return el;
        };
        const pillEl = makeEl("button", "autopilotStatusPill");
        const docEl = makeEl("html");
        const mainEl = makeEl("main");
        const sandbox = {
          window: {
            location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
            history: { replaceState() {} },
            localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
            matchMedia: () => ({ matches: false, addEventListener() {} }),
            __EOS_SNAPSHOT__: { meta: { repo_id: "r1", repo_name: "Repo 1", counts: {} }, epics: [], items: [], board: { messages: [], presence: [] } },
            __EOS_RUNTIME__: { live_api: "/api/snapshot.json", writable: true, autopilot_status_api: "/api/autopilot/status", autopilot_kill_switch_api: "/api/autopilot/kill-switch", csrf_token: "tok" },
            __EOS_I18N_META__: localesMeta,
            __EOS_I18N_EN__: enCatalog,
            __EOS_I18N_BUNDLES__: bundles,
            addEventListener() {},
          },
          document: {
            documentElement: docEl,
            body: makeEl("body"),
            getElementById: (id) => byId.get(id) || makeEl("div", id),
            createElement: (t) => makeEl(t),
            querySelector: (sel) => (sel === "main.main" ? mainEl : makeEl("div")),
            querySelectorAll: () => [],
            addEventListener() {},
          },
          navigator: { languages: ["en-US"], language: "en-US" },
          localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
          history: { replaceState() {} },
          HTMLDialogElement: function () {},
          AbortController,
          ResizeObserver: class { observe() {} disconnect() {} },
          URL, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
          setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, console,
          module: { exports: {} },
        };
        sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
        sandbox.globalThis = sandbox;
        vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
        const app = sandbox.module.exports;

        const payload = {
          ok: true,
          kill_switch: { active: false, reason: "", actor: "" },
          budget: { spent_usd: 7.5, cap_usd: 10.0, ratio: 0.75, pct: 75.0, spend_band: "amber", action: "downshift_worker", reason: "Approaching 80%" },
          agents: [{ agent: "<script>alert(1)</script>", profile: "engineer", runner: "codex", budget_band: "amber", pid: 4242, pgid: 4242, status: "active", managed_by_autopilot: true }],
          reflex: { config: { rules_count: 1, enabled_rules_count: 1 }, rules: [{ id: "rule-1", event_type: "addressed", wake_classification: "addressed", cooldown_seconds: 30, max_hops: 3 }], counters: { total_evaluations: 4, total_allowed_wakes: 2, total_suppressed: 1, total_hop_blocks: 0, total_cooldown_blocks: 1 } },
          skills: { admitted_count: 1, verified_count: 1, quarantined_count: 1, tampered_count: 0, verified_ids: ["sk-1"], tampered: [], admitted_skills: [{ skill_id: "sk-1", name: "Safe Test Runner", sha256: "abcdef1234567890" }], observations: [{ observation_id: "obs-1", title: "Quarantined Hint" }] },
          ledger: { total_wins: 3, total_losses: 1, win_rate: 0.75, recent: [{ outcome: "win", card_uid: "EPIC_001/S1-01", summary: "Clean pass", recorded_at: "2026-12-09T12:00:00Z" }] },
          profiles: [{ name: "basic", source: "builtin", allow_count: 5, deny_count: 9, max_workers: 1, description: "Basic profile" }],
        };

        app.state.autopilotData = payload;
        app.syncAutopilotControlPill();
        assert.strictEqual(pillEl.hidden, false);
        assert(pillEl.textContent.includes("Amber"));

        const htmlOut = app.renderAutopilotModuleBody(payload);
        assert(!htmlOut.includes("<script>alert(1)</script>"), "XSS payload must be escaped!");
        assert(htmlOut.includes("&lt;script&gt;alert(1)&lt;/script&gt;"));
        assert(htmlOut.includes("Safe Test Runner"));
        assert(htmlOut.includes("Quarantined Hint"));
        assert(htmlOut.includes("Emergency Stop"));

        (async () => {
          await app.setLocale("ar");
          assert.strictEqual(docEl.dir, "rtl");
          const arHtml = app.renderAutopilotModuleBody(payload);
          assert(arHtml.includes(arCatalog["autopilot.budget_title"]));
          assert(arHtml.includes(arCatalog["autopilot.agents_title"]));
          assert(arHtml.includes(arCatalog["autopilot.kill_btn_trigger"].replace("<", "&lt;")));
          await app.setLocale("en");
          assert.strictEqual(docEl.dir, "ltr");

          app.state.autopilotKillReason = "stale-reason";
          app.state.autopilotKillConfirm = true;
          app.resetRepoFocusState();
          assert.strictEqual(app.state.autopilotData, null);
          assert.strictEqual(app.state.autopilotKillReason, "");
          assert.strictEqual(app.state.autopilotKillConfirm, false);

          console.log("NODE_AUTOPILOT_OK");
        })().catch((err) => { console.error(err); process.exit(1); });
        """
    )
    assert "NODE_AUTOPILOT_OK" in out


def test_local_assistant_v170_autopilot_queries(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "chat-v170-repo")
    _create_epic(repo, "EPIC_030_CHT")
    snap = cns_site.site_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    cases = [
        ("What's new in EOS v1.7.0?", ["Autopilot", "Kill-Switch", "Budget Pacing", "Reflex", "Admitted Skills"]),
        ("How does the global kill-switch work?", ["kill_switch.json", "SIGTERM", "SIGKILL", "/api/autopilot/kill-switch"]),
        ("Explain green amber orange red budget pacing", ["allow_full", "downshift_worker", "freeze_new_launches", "hard_halt"]),
        ("How does the $0 reflex tree work?", ["$0", "evaluate_reflex_dispatch_gate", "cooldown"]),
        ("How do admitted skills and quarantined observations work?", ["SHA-256", "quarantined", "verify_admitted_skills"]),
        ("How does eos acp local transport work?", ["eos acp", "JSON-RPC", "session/prompt"]),
    ]
    for prompt, expected in cases:
        res = cns_control.handle_chat_message(repo, snap, prompt, writable=False)
        assert res["provider"] == "local"
        reply_low = res["reply"].lower()
        for tok in expected:
            assert tok.lower() in reply_low, f"Missing {tok!r} in reply for {prompt!r}:\n{res['reply']}"
