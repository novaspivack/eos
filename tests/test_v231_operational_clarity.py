"""Unit and integration tests for SwarmCNS v2.3.1 operational clarity (S47-01).

Covers:
- Pure deterministic ``cns_ambient.classify_peer_activity()`` and enriched
  ``get_ambient_status()`` / ``format_ambient_radar()`` activity tags
  (``running``, ``editing``, ``idle``) and counts summary.
- Derived ``epic.compute_epic_execution_state()`` (``planned | idle | running |
  blocked | complete``) across ``epic.py status``, ``cns_top.py``, and
  ``cns_site.py`` Dashboard snapshots.
- Dashboard UI execution-state pills in ``app.js`` (Node DOM) and native
  14-locale parity for ``status.exec_planned``, ``status.exec_idle``, and
  ``status.exec_running``.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_ambient  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_site  # noqa: E402
import cns_top  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


def _make_cns_repo(tmp_path: Path, name: str = "clarity_repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    install_mod.install(repo, with_starter=False)
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init cns repo")
    return repo


def _init_epic_with_cards(
    repo: Path,
    epic_id: str,
    title: str,
    *,
    charter_status: str = "active",
    cards: list[dict[str, Any]] | None = None,
) -> Path:
    ep_dir = repo / "specs" / epic_id
    epic_mod.init_epic(ep_dir, epic_id, title, light=True)
    epic_md = ep_dir / "_cns" / "EPIC.md"
    raw = epic_md.read_text(encoding="utf-8")
    if charter_status != "active":
        raw = raw.replace("status: active\n", f"status: {charter_status}\n", 1)
        if charter_status == "complete":
            raw = raw.replace('open_items: ["execution state: see _cns/STATE.md (open work is not restated here)"]', 'open_items: ["none"]', 1)
        epic_md.write_text(raw, encoding="utf-8")

    for spec in cards or []:
        cid = str(spec["id"])
        st = str(spec.get("status") or "todo")
        agent = spec.get("agent")
        meta: dict[str, Any] = {
            "id": cid,
            "title": str(spec.get("title") or f"Task {cid}"),
            "stage": "S1",
            "status": st,
            "depends_on": list(spec.get("depends_on") or []),
            "evidence": [],
            "updated": "2026-12-15",
        }
        if agent:
            meta["agent"] = agent
        body = f"# {cid}\n\n## History\n\n- 2026-12-15 09:00 ET — created.\n"
        (ep_dir / "_cns" / "work" / f"{cid}.md").write_text(
            f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n{body}",
            encoding="utf-8",
        )
    ep_obj = epic_mod.load_epic(ep_dir, repo_root=repo)
    epic_mod.render_epic(ep_obj)
    return ep_dir


# ---------------------------------------------------------------------------
# 1. Peer activity classification & ambient radar clarity
# ---------------------------------------------------------------------------


def test_classify_peer_activity_deterministic_matrix() -> None:
    sess = {"session_id": "s1", "agent": "planner"}

    assert cns_ambient.classify_peer_activity(sess, has_active_lease=False) == "idle"
    assert cns_ambient.classify_peer_activity(
        sess, has_active_lease=False, active_presence_cards=["", "  "], has_active_presence=False
    ) == "idle"
    assert cns_ambient.classify_peer_activity(sess, has_active_lease=True) == "editing"
    assert cns_ambient.classify_peer_activity(sess, has_active_lease=False, has_active_presence=True) == "running"
    assert cns_ambient.classify_peer_activity(
        sess, has_active_lease=False, active_presence_cards=["S103-01"]
    ) == "running"
    # Running takes precedence over editing when both lease and active presence exist
    assert cns_ambient.classify_peer_activity(
        sess, has_active_lease=True, active_presence_cards=["S103-01"], has_active_presence=True
    ) == "running"


def test_ambient_status_idle_planning_chat_and_mixed_peers(tmp_path: Path) -> None:
    repo = _make_cns_repo(tmp_path, "ambient_clarity")
    t0 = 1_797_300_000.0

    # 1. Idle planning chat: heartbeat only, 0 leases, 0 active presence
    cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-observer",
        agent="ag-observer",
        tool="antigravity",
        now_ts=t0,
    )
    cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-plan",
        agent="claude-plan",
        tool="claude",
        intent="planning architecture",
        now_ts=t0 + 5.0,
    )

    st_idle = cns_ambient.get_ambient_status(repo, session_id="sess-observer", now_ts=t0 + 20.0)
    assert st_idle["running_peer_count"] == 0
    assert st_idle["editing_peer_count"] == 0
    assert st_idle["idle_peer_count"] == 1
    assert len(st_idle["peers"]) == 1
    p_plan = st_idle["peers"][0]
    assert p_plan["activity"] == "idle"
    assert p_plan["active_cards"] == []
    assert p_plan["has_active_lease"] is False
    assert p_plan["idle_seconds"] == 15
    assert st_idle["radar"].startswith("[CNS AMBIENT] Peers(1): ")
    assert "claude-plan(claude)[idle]" in st_idle["radar"]
    assert "(0 running, 0 editing)" in st_idle["radar"]
    assert len(st_idle["radar"]) <= cns_ambient.MAX_RADAR_CHARS

    # 2. Add an editing peer (live file lease, no active presence) and a running peer (active presence + card)
    cns_ambient.acquire_ambient_lease(
        repo,
        session_id="sess-edit",
        agent="codex-edit",
        tool="codex",
        paths=["src/app.py"],
        now_ts=t0 + 10.0,
    )
    cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-run",
        agent="ag-worker",
        tool="antigravity",
        now_ts=t0 + 12.0,
    )
    cns_board.record_presence(
        repo,
        agent="ag-worker",
        session_id="sess-run",
        tool="antigravity",
        status="active",
        epic="EPIC_001_RUN",
        card="S103-01",
    )

    st_mix = cns_ambient.get_ambient_status(repo, session_id="sess-observer", now_ts=t0 + 25.0)
    assert st_mix["running_peer_count"] == 1
    assert st_mix["editing_peer_count"] == 1
    assert st_mix["idle_peer_count"] == 1

    by_sid = {p["session_id"]: p for p in st_mix["peers"]}
    assert by_sid["sess-run"]["activity"] == "running"
    assert by_sid["sess-run"]["active_cards"] == ["S103-01"]
    assert by_sid["sess-edit"]["activity"] == "editing"
    assert by_sid["sess-edit"]["has_active_lease"] is True
    assert by_sid["sess-plan"]["activity"] == "idle"
    assert by_sid["sess-plan"]["has_active_lease"] is False

    radar = st_mix["radar"]
    assert "[CNS AMBIENT] Peers(3): " in radar
    assert "ag-worker(antigravity)[running:S103-01]" in radar
    assert "codex-edit(codex)[editing:src/app.py]" in radar
    assert "claude-plan(claude)[idle]" in radar
    assert "(1 running, 1 editing)" in radar
    assert len(radar) <= cns_ambient.MAX_RADAR_CHARS


def test_ambient_status_private_editing_redaction_and_corrupt_presence_failsafe(tmp_path: Path) -> None:
    repo = _make_cns_repo(tmp_path, "ambient_priv")
    t0 = 1_797_301_000.0

    cns_ambient.heartbeat_ambient_session(repo, session_id="sess-me", agent="me", tool="antigravity", now_ts=t0)
    cns_ambient.acquire_ambient_lease(
        repo,
        session_id="sess-priv",
        agent="priv-ed",
        tool="claude",
        paths=["internal/private/roadmap.md"],
        now_ts=t0 + 1.0,
    )
    # Corrupt presence.json must fail-safe to empty list rather than crashing get_ambient_status
    (repo / ".cns-board" / "presence.json").write_text("{broken-json", encoding="utf-8")

    st = cns_ambient.get_ambient_status(repo, session_id="sess-me", exclude_private=True, now_ts=t0 + 2.0)
    assert st["editing_peer_count"] == 1
    assert "roadmap.md" not in st["radar"]
    assert "priv-ed(claude)[editing:private]" in st["radar"]
    assert "(0 running, 1 editing)" in st["radar"]


# ---------------------------------------------------------------------------
# 2. Derived Epic Execution State across epic.py, cns_top.py, cns_site.py
# ---------------------------------------------------------------------------


def test_compute_epic_execution_state_all_branches() -> None:
    for closed in ("complete", "superseded", "investigation-record", " COMPLETE "):
        assert epic_mod.compute_epic_execution_state(
            closed,
            {"in_progress": 2, "blocked": 1, "done": 0},
            active_presence_count=3,
            running_chain_count=1,
        ) == "complete"

    assert epic_mod.compute_epic_execution_state("active", {"in_progress": 1, "done": 0}) == "running"
    assert epic_mod.compute_epic_execution_state("active", {"in_progress": 0, "done": 0}, active_presence_count=1) == "running"
    assert epic_mod.compute_epic_execution_state("active", {"in_progress": 0, "done": 0}, running_chain_count=1) == "running"
    assert epic_mod.compute_epic_execution_state("active", {"in_progress": 0, "blocked": 1, "done": 2}) == "blocked"
    assert epic_mod.compute_epic_execution_state("active", {"todo": 4, "in_progress": 0, "blocked": 0, "done": 0}) == "planned"
    assert epic_mod.compute_epic_execution_state("active", {"todo": 2, "in_progress": 0, "blocked": 0, "done": 2}) == "idle"


def test_epic_execution_state_cli_top_and_site_snapshot(tmp_path: Path) -> None:
    repo = _make_cns_repo(tmp_path, "exec_state_repo")
    ep_planned = _init_epic_with_cards(
        repo,
        "EPIC_001_PLN",
        "Planned Epic",
        cards=[{"id": "S1-01", "status": "todo"}],
    )
    ep_idle = _init_epic_with_cards(
        repo,
        "EPIC_002_IDL",
        "Idle Epic",
        cards=[{"id": "S1-01", "status": "done"}, {"id": "S1-02", "status": "todo"}],
    )
    ep_running = _init_epic_with_cards(
        repo,
        "EPIC_003_RUN",
        "Running Epic",
        cards=[{"id": "S1-01", "status": "in_progress", "agent": "worker-1"}],
    )
    ep_complete = _init_epic_with_cards(
        repo,
        "EPIC_004_CMP",
        "Complete Epic",
        charter_status="complete",
        cards=[{"id": "S1-01", "status": "done"}],
    )

    # 1. epic.py status --epic ... (both JSON and human output) + existing card status update still works
    for ep_dir, expected_exec in (
        (ep_planned, "planned"),
        (ep_idle, "idle"),
        (ep_running, "running"),
        (ep_complete, "complete"),
    ):
        buf_json = io.StringIO()
        with redirect_stdout(buf_json):
            rc = epic_mod.main(["status", "--epic", str(ep_dir), "--json"])
        assert rc == 0
        payload = json.loads(buf_json.getvalue())
        assert payload["execution_state"] == expected_exec

        buf_txt = io.StringIO()
        with redirect_stdout(buf_txt):
            rc_txt = epic_mod.main(["status", "--epic", str(ep_dir)])
        assert rc_txt == 0
        out_txt = buf_txt.getvalue()
        assert f"execution: {expected_exec} (" in out_txt
        assert "charter:" in out_txt

    # 2. cns_top.py snapshot & plain rendering
    top_snap = cns_top.collect_top_snapshot(repo, force=True)
    assert top_snap["running_epics_count"] == 1
    assert top_snap["planned_epics_count"] == 1
    assert top_snap["idle_epics_count"] == 1
    top_by_id = {e["id"]: e for e in top_snap["epics"]}
    assert top_by_id["EPIC_001_PLN"]["execution_state"] == "planned"
    assert top_by_id["EPIC_002_IDL"]["execution_state"] == "idle"
    assert top_by_id["EPIC_003_RUN"]["execution_state"] == "running"
    assert top_by_id["EPIC_004_CMP"]["execution_state"] == "complete"

    plain_top = cns_top.render_plain_snapshot(top_snap, width=100, no_color=True)
    assert "Epics: running=1 planned=1 idle=1" in plain_top

    # 3. cns_site.py Dashboard snapshot
    site_snap = cns_site.site_snapshot(repo, epic_mod=epic_mod)
    site_by_id = {e["id"]: e for e in site_snap["epics"]}
    assert site_by_id["EPIC_001_PLN"]["execution_state"] == "planned"
    assert site_by_id["EPIC_002_IDL"]["execution_state"] == "idle"
    assert site_by_id["EPIC_003_RUN"]["execution_state"] == "running"
    assert site_by_id["EPIC_004_CMP"]["execution_state"] == "complete"

    # 4. Active presence flips planned epic to running dynamically
    cns_board.record_presence(
        repo,
        agent="swarm-lead",
        session_id="sess-lead",
        tool="antigravity",
        status="active",
        epic="EPIC_001_PLN",
        card="S1-01",
    )
    buf_p_after = io.StringIO()
    with redirect_stdout(buf_p_after):
        assert epic_mod.main(["status", "--epic", str(ep_planned), "--json"]) == 0
    assert json.loads(buf_p_after.getvalue())["execution_state"] == "running"

    top_after = cns_top.collect_top_snapshot(repo, force=True)
    assert top_after["running_epics_count"] == 2
    assert top_after["planned_epics_count"] == 0

    site_after = cns_site.site_snapshot(repo, epic_mod=epic_mod)
    assert {e["id"]: e["execution_state"] for e in site_after["epics"]}["EPIC_001_PLN"] == "running"

    # 5. Existing card status mutation command still works unchanged
    assert epic_mod.main(["status", "S1-01", "done", "--epic", str(ep_planned), "--note", "completed card"]) == 0
    assert epic_mod.parse_card(ep_planned / "_cns" / "work" / "S1-01.md").status == "done"


# ---------------------------------------------------------------------------
# 3. Dashboard UI execution_state pills & 14-locale parity
# ---------------------------------------------------------------------------


def test_dashboard_execution_state_pills_and_14_locales() -> None:
    i18n_dir = FRAMEWORK / "site_assets" / "i18n"
    locales_meta = json.loads((i18n_dir / "locales.json").read_text(encoding="utf-8"))
    assert len(locales_meta) == 14
    req_keys = ("status.exec_planned", "status.exec_idle", "status.exec_running")
    for loc in locales_meta:
        cat = json.loads((i18n_dir / f"{loc['code']}.json").read_text(encoding="utf-8"))
        for k in req_keys:
            assert k in cat and isinstance(cat[k], str) and cat[k].strip(), f"{loc['code']}.json missing {k}"

    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node not installed")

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
    value: "",
    textContent: "",
    children: [],
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) { htmlBuf = String(val == null ? "" : val); },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild() {},
    insertBefore(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    insertAdjacentElement(_pos, c) { if (c && c.id) byId.set(c.id, c); return c; },
    remove() {},
    focus() {},
    scrollIntoView() {},
    showModal() {},
    close() {},
    closest() { return null; },
    addEventListener() {},
    querySelector(sel) {
      if (typeof sel === "string" && sel.startsWith("#")) return byId.get(sel.slice(1)) || null;
      return null;
    },
    querySelectorAll() { return []; },
  };
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
};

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
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner"
]) {
  body.appendChild(makeEl("div", { id }));
}

const snap = {
  meta: { repo_id: "r1", repo_name: "Clarity Repo", enabled_modules: [], counts: { epics: 3, streams: 1, cards: 3, ready_now: 2, done: 1 } },
  streams: [{ id: "epics", title: "Epics", kind: "delivery_epic" }],
  epics: [
    {
      id: "EPIC_001_PLN", epic_num: 1, title: "Planned Epic", stream_id: "epics", stream_title: "Epics",
      stream_kind: "delivery_epic", health: "active", charter_status: "active", execution_state: "planned",
      status_summary: { todo: 1, ready: 1, in_progress: 0, blocked: 0, done: 0, moved: 0, total: 1 },
      specs: [], master_doc: null,
    },
    {
      id: "EPIC_002_IDL", epic_num: 2, title: "Idle Epic", stream_id: "epics", stream_title: "Epics",
      stream_kind: "delivery_epic", health: "active", charter_status: "active", execution_state: "idle",
      status_summary: { todo: 1, ready: 1, in_progress: 0, blocked: 0, done: 1, moved: 0, total: 2 },
      specs: [], master_doc: null,
    },
    {
      id: "EPIC_003_RUN", epic_num: 3, title: "Running Epic", stream_id: "epics", stream_title: "Epics",
      stream_kind: "delivery_epic", health: "active", charter_status: "active", execution_state: "running",
      status_summary: { todo: 0, ready: 0, in_progress: 1, blocked: 0, done: 0, moved: 0, total: 1 },
      specs: [], master_doc: null,
    },
  ],
  items: [
    { uid: "EPIC_001_PLN/S1-01", id: "S1-01", item_kind: "card", epic_id: "EPIC_001_PLN", title: "Planned task", status: "todo", effective_status: "ready", depends_on: [] },
    { uid: "EPIC_002_IDL/S1-01", id: "S1-01", item_kind: "card", epic_id: "EPIC_002_IDL", title: "Done task", status: "done", effective_status: "done", depends_on: [] },
    { uid: "EPIC_002_IDL/S1-02", id: "S1-02", item_kind: "card", epic_id: "EPIC_002_IDL", title: "Idle next", status: "todo", effective_status: "ready", depends_on: [] },
    { uid: "EPIC_003_RUN/S1-01", id: "S1-01", item_kind: "card", epic_id: "EPIC_003_RUN", title: "Active task", status: "in_progress", effective_status: "in_progress", depends_on: [] },
  ],
  board: { active_count: 0, presence: [], messages: [], reservations: [] },
  decisions: [],
  owner_inbox: [],
};

const sandbox = {
  window: {
    location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/#overview" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: snap,
    __EOS_RUNTIME__: { live_api: null, writable: false },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: bundles.en,
    __EOS_I18N_BUNDLES__: bundles,
    addEventListener() {},
  },
  document: {
    body,
    documentElement: makeEl("html", { lang: "en-US", dir: "ltr" }),
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === ".tabs" ? navTabs : sel === "main.main" ? mainEl : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  history: { replaceState() {} },
  HTMLDialogElement: function() {},
  AbortController,
  ResizeObserver: class { observe() {} disconnect() {} },
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {}, console,
  module: { exports: {} },
};
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

app.renderOverview();
const ovHtml = byId.get("panel-overview").innerHTML;
assert(ovHtml.includes('data-epic-exec-state="planned"'), "Overview must render planned pill");
assert(ovHtml.includes('data-epic-exec-state="idle"'), "Overview must render idle pill");
assert(ovHtml.includes(">Planned<"), "Overview must render Planned label");
assert(ovHtml.includes(">Idle<"), "Overview must render Idle label");

app.renderEpics();
const epHtml = byId.get("panel-epics").innerHTML;
assert(epHtml.includes('data-epic-exec-state="planned"'), "Epics tab must render planned pill");
assert(epHtml.includes('data-epic-exec-state="idle"'), "Epics tab must render idle pill");
assert(epHtml.includes('data-epic-exec-state="running"'), "Epics tab must render running pill");
assert(epHtml.includes(">Running<"), "Epics tab must render Running label");

console.log("EXECUTION_STATE_UI_OK");
'''
    proc = subprocess.run([node_bin, "-e", node_script], cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    assert "EXECUTION_STATE_UI_OK" in proc.stdout


def test_same_agent_idle_session_not_classified_as_running(tmp_path: Path) -> None:
    """P2-2 regression: an idle session sharing an agent name with a running session stays idle."""
    repo = tmp_path / "same_agent_repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    now = time.time()

    cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-active",
        agent="coordinator",
        tool="antigravity",
        ttl_seconds=900,
        now_ts=now,
    )
    cns_ambient.heartbeat_ambient_session(
        repo,
        session_id="sess-idle",
        agent="coordinator",
        tool="antigravity",
        ttl_seconds=900,
        now_ts=now,
    )
    cns_board.record_presence(
        repo,
        agent="coordinator",
        tool="antigravity",
        session_id="sess-active",
        epic="EPIC_047_POL",
        card="S47-01",
        status="active",
    )

    st = cns_ambient.get_ambient_status(repo, session_id="sess-observer", now_ts=now)
    by_sid = {p["session_id"]: p for p in st["peers"]}
    assert by_sid["sess-active"]["activity"] == "running"
    assert by_sid["sess-active"]["active_cards"] == ["S47-01"]
    assert by_sid["sess-idle"]["activity"] == "idle"
    assert by_sid["sess-idle"]["active_cards"] == []
    assert st["running_peer_count"] == 1
    assert st["idle_peer_count"] == 1
    assert "(1 running, 0 editing)" in st["radar"]
    assert "coordinator(antigravity)[running:S47-01]" in st["radar"]
    assert "coordinator(antigravity)[idle]" in st["radar"]

