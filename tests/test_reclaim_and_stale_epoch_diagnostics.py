"""Tests for EPIC_041_CSH S1-07:

1. Structured ``StaleClaimEpochError`` diagnostics across ``claim``, ``release``, and ``update``
   CLI and ``--json`` error paths, plus best-effort displaced-agent board notifications.
2. 4-signal reclaim liveness telemetry (``presence_age_minutes``, ``transcript_age_seconds``,
   ``pid_alive``, ``dirty``) + ``owner_state_hint`` (``sleeping``, ``dead``, ``active``, ``unknown``)
   persisted to reclaim History entries and card metadata (``reclaim_liveness``).
3. Dashboard Card Inspector rendering in ``app.js`` across all 14 locales (including RTL ``ar``/``he``).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(tmp_path: Path, *, reclaim_yaml: str = "") -> tuple[Path, epic_mod.Epic]:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "owner@example.com")
    _git(repo, "config", "user.name", "Owner")
    (repo / ".gitignore").write_text(".cns-board/\n.cns-local/\n.eos-board/\n.eos-local/\n", encoding="utf-8")
    (repo / "cns").mkdir()
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    cfg_text = "worktree:\n  enabled: false\n" + reclaim_yaml
    (repo / "cns" / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_DGN"
    epic_mod.init_epic(ep_dir, "EPIC_001_DGN", "Diagnostics Epic", scope="Test S1-07 diagnostics.")
    ep = epic_mod.load_epic(ep_dir)
    _git(repo, "add", ".gitignore", "cns", "specs", "src")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()


def test_stale_claim_epoch_cli_json_and_board_notify_for_claim_release_update(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, ep = _init_repo(tmp_path)
    epic_mod.new_card(ep, "S1-01", "Epoch guarded card", "S1")

    # Worker A claims at epoch 1, then gets reclaimed -> epoch advances to 2, then Worker B claims at epoch 3.
    epic_mod.claim_card(ep, "S1-01", agent="worker-a", owner_pid=999999, note="initial claim")
    epic_mod.reclaim_card(ep, "S1-01", by_handle="coordinator", reason="worker-a exited", repo_root=repo)
    epic_mod.claim_card(ep, "S1-01", agent="worker-b", note="worker-b took over")
    assert epic_mod.card_claim_epoch(epic_mod.parse_card(ep.work / "S1-01.md")) == 3

    # 1. `claim` CLI (text + --json) with stale epoch=1 -> explicit StaleClaimEpochError + board notification
    capsys.readouterr()
    rc_cl_txt = epic_mod.main([
        "claim", "S1-01", "--epic", str(ep.root),
        "--agent", "worker-a", "--expected-claim-epoch", "1",
    ])
    assert rc_cl_txt == 1
    out_cl = capsys.readouterr()
    assert "StaleClaimEpochError" in out_cl.err
    assert "expected_epoch=1" in out_cl.err
    assert "actual_epoch=3" in out_cl.err
    assert "current_holder=worker-b" in out_cl.err

    rc_cl_json = epic_mod.main([
        "claim", "S1-01", "--epic", str(ep.root),
        "--agent", "worker-a", "--expected-claim-epoch", "1", "--json",
    ])
    assert rc_cl_json == 1
    payload_cl = json.loads(capsys.readouterr().out)
    assert payload_cl["ok"] is False
    assert payload_cl["error"] == "StaleClaimEpochError"
    assert payload_cl["error_type"] == "StaleClaimEpochError"
    assert payload_cl["expected_epoch"] == 1
    assert payload_cl["actual_epoch"] == 3
    assert payload_cl["current_holder"] == "worker-b"

    # 2. `release` CLI (text + --json) with stale epoch=1
    rc_rl_txt = epic_mod.main([
        "release", "S1-01", "--epic", str(ep.root),
        "--agent", "worker-a", "--status", "done", "--expected-claim-epoch", "1",
    ])
    assert rc_rl_txt == 1
    out_rl = capsys.readouterr()
    assert "StaleClaimEpochError" in out_rl.err
    assert "expected_epoch=1" in out_rl.err
    assert "actual_epoch=3" in out_rl.err
    assert "current_holder=worker-b" in out_rl.err

    rc_rl_json = epic_mod.main([
        "release", "S1-01", "--epic", str(ep.root),
        "--agent", "worker-a", "--status", "done", "--expected-claim-epoch", "1", "--json",
    ])
    assert rc_rl_json == 1
    payload_rl = json.loads(capsys.readouterr().out)
    assert payload_rl["error"] == "StaleClaimEpochError"
    assert payload_rl["expected_epoch"] == 1
    assert payload_rl["actual_epoch"] == 3
    assert payload_rl["current_holder"] == "worker-b"

    # 3. `update` (alias for `status`) CLI (text + --json) with stale epoch=1
    rc_up_txt = epic_mod.main([
        "update", "S1-01", "blocked", "--epic", str(ep.root),
        "--agent", "worker-a", "--note", "stale update", "--expected-claim-epoch", "1",
    ])
    assert rc_up_txt == 1
    out_up = capsys.readouterr()
    assert "StaleClaimEpochError" in out_up.err
    assert "expected_epoch=1" in out_up.err
    assert "actual_epoch=3" in out_up.err
    assert "current_holder=worker-b" in out_up.err

    rc_up_json = epic_mod.main([
        "update", "S1-01", "blocked", "--epic", str(ep.root),
        "--agent", "worker-a", "--note", "stale update", "--expected-claim-epoch", "1", "--json",
    ])
    assert rc_up_json == 1
    payload_up = json.loads(capsys.readouterr().out)
    assert payload_up["error"] == "StaleClaimEpochError"
    assert payload_up["expected_epoch"] == 1
    assert payload_up["actual_epoch"] == 3
    assert payload_up["current_holder"] == "worker-b"

    # 4. Structured board notification posted to displaced agent (@worker-a) for claim/release/update
    msgs = cns_board.read_messages(repo, for_agent="worker-a", kind="warning", limit=20)
    stale_msgs = [m for m in msgs if "[StaleClaimEpochError]" in str(m.get("message") or "")]
    assert len(stale_msgs) >= 3
    ops_seen = {
        op
        for m in stale_msgs
        for op in ("(claim)", "(release)", "(update)")
        if op in str(m.get("message") or "")
    }
    assert ops_seen == {"(claim)", "(release)", "(update)"}
    for m in stale_msgs:
        assert m["to"] == "@worker-a"
        assert m["card"] == "S1-01"
        assert "expected_epoch=1" in m["message"]
        assert "actual_epoch=3" in m["message"]
        assert "current_holder=worker-b" in m["message"]

    # 5. Matching epoch succeeds cleanly with --json on update & release
    rc_up_ok = epic_mod.main([
        "update", "S1-01", "in_progress", "--epic", str(ep.root),
        "--agent", "worker-b", "--note", "valid update", "--expected-claim-epoch", "3", "--json",
    ])
    assert rc_up_ok == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    rc_rl_ok = epic_mod.main([
        "release", "S1-01", "--epic", str(ep.root),
        "--agent", "worker-b", "--status", "todo", "--note", "clean handoff", "--expected-claim-epoch", "3", "--json",
    ])
    assert rc_rl_ok == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_stale_claim_epoch_never_crashes_when_board_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep = _init_repo(tmp_path)
    epic_mod.new_card(ep, "S1-01", "Boardless epoch check", "S1")
    epic_mod.claim_card(ep, "S1-01", agent="worker-b", note="claimed")

    def _boom(*_args: Any, **_kwargs: Any) -> Any:
        raise OSError("board unavailable")

    monkeypatch.setattr(cns_board, "post_message", _boom)

    with pytest.raises(epic_mod.StaleClaimEpochError) as exc_info:
        epic_mod.claim_card(ep, "S1-01", agent="worker-a", expected_claim_epoch=0)
    assert exc_info.value.expected_epoch == 0
    assert exc_info.value.actual_epoch == 1
    assert exc_info.value.current_holder == "worker-b"


def test_reclaim_persists_4_liveness_signals_and_owner_state_hints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reclaim_yaml = (
        "reclaim:\n"
        "  local_stall_minutes: 15\n"
        "  idle_timeout_minutes: 60\n"
        "  retry_loop_threshold: 4\n"
    )
    repo, ep = _init_repo(tmp_path, reclaim_yaml=reclaim_yaml)
    epic_mod.new_card(ep, "S1-01", "Dead PID dirty card", "S1")
    epic_mod.new_card(ep, "S1-02", "Sleeping live PID card", "S1")
    epic_mod.new_card(ep, "S1-03", "Active thrashing card", "S1")
    epic_mod.new_card(ep, "S1-04", "Unclaimed unknown card", "S1")

    # Unknown when unclaimed
    unk = epic_mod.assess_card_liveness(ep, epic_mod.parse_card(ep.work / "S1-04.md"), repo_root=repo)
    assert unk["owner_state_hint"] == "unknown"

    # Case 1: Dead PID + dirty working tree -> owner_state_hint == "dead"
    epic_mod.claim_card(ep, "S1-01", agent="dead-worker", owner_pid=999999, note="working")
    (repo / "src" / "app.py").write_text("VALUE = 99\n", encoding="utf-8")
    live_dead = epic_mod.assess_card_liveness(ep, epic_mod.parse_card(ep.work / "S1-01.md"), repo_root=repo)
    assert live_dead["pid_alive"] is False
    assert live_dead["dirty"] is True
    assert live_dead["owner_state_hint"] == "dead"
    assert "exited" in live_dead["owner_state_summary"].lower()

    rec_dead = epic_mod.reclaim_card(ep, "S1-01", by_handle="coordinator", reason="PID exited", repo_root=repo)
    assert rec_dead["reclaim_liveness"]["owner_state_hint"] == "dead"
    assert rec_dead["reclaim_liveness"]["pid_alive"] is False
    assert rec_dead["reclaim_liveness"]["dirty"] is True
    assert rec_dead["reclaim_liveness"]["presence_age_minutes"] is not None

    dead_card_text = (ep.work / "S1-01.md").read_text(encoding="utf-8")
    assert "[liveness: owner_state=dead;" in dead_card_text
    assert "pid_alive=false" in dead_card_text
    assert "dirty=true" in dead_card_text
    dead_card_obj = epic_mod.parse_card(ep.work / "S1-01.md")
    assert isinstance(dead_card_obj.meta.get("reclaim_liveness"), dict)
    assert dead_card_obj.meta["reclaim_liveness"]["owner_state_hint"] == "dead"

    # Clean tree for remaining cases
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")

    # Case 2: Live PID + silent presence (> 15m) + no transcript -> owner_state_hint == "sleeping"
    epic_mod.claim_card(ep, "S1-02", agent="sleepy-worker", owner_pid=os.getpid(), note="claimed")
    future_now = datetime.now(timezone.utc) + timedelta(minutes=25)
    live_sleep = epic_mod.assess_card_liveness(
        ep, epic_mod.parse_card(ep.work / "S1-02.md"), repo_root=repo, now=future_now
    )
    assert live_sleep["pid_alive"] is True
    assert live_sleep["stalled"] is True
    assert live_sleep["owner_state_hint"] == "sleeping"
    assert "sleeping" in live_sleep["owner_state_summary"].lower()

    rec_sleep = epic_mod.reclaim_card(
        ep, "S1-02", by_handle="coordinator", reason="silent holder", repo_root=repo, now=future_now
    )
    assert rec_sleep["reclaim_liveness"]["owner_state_hint"] == "sleeping"
    assert rec_sleep["reclaim_liveness"]["pid_alive"] is True
    assert rec_sleep["reclaim_liveness"]["presence_age_minutes"] == pytest.approx(25.0, abs=1.0)
    sleep_text = (ep.work / "S1-02.md").read_text(encoding="utf-8")
    assert "[liveness: owner_state=sleeping;" in sleep_text

    # Case 3: Live PID + fresh transcript retry loop -> owner_state_hint == "active"
    sid = "conv-s107-active"
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", sid)
    tx_log = (
        tmp_path
        / "home"
        / ".gemini"
        / "antigravity"
        / "brain"
        / sid
        / ".system_generated"
        / "logs"
        / "transcript.jsonl"
    )
    tx_log.parent.mkdir(parents=True, exist_ok=True)
    tx_log.write_text(
        "\n".join(
            json.dumps({"tool": "Bash", "command": "pytest", "status": "failed", "error": "boom"})
            for _ in range(4)
        )
        + "\n",
        encoding="utf-8",
    )
    now_ts = time.time()
    os.utime(tx_log, (now_ts, now_ts))
    epic_mod.claim_card(
        ep, "S1-03", agent="active-thrasher", owner_pid=os.getpid(), session_tool="antigravity", session_id=sid
    )
    live_act = epic_mod.assess_card_liveness(ep, epic_mod.parse_card(ep.work / "S1-03.md"), repo_root=repo)
    assert live_act["pid_alive"] is True
    assert live_act["transcript_age_seconds"] is not None
    assert live_act["owner_state_hint"] == "active"

    rec_act = epic_mod.reclaim_card(ep, "S1-03", by_handle="coordinator", reason="retry loop", repo_root=repo)
    assert rec_act["reclaim_liveness"]["owner_state_hint"] == "active"
    assert rec_act["reclaim_liveness"]["transcript_age_seconds"] is not None

    # Reclaimed cards pass strict schema validation cleanly after render
    epic_mod.render_epic(ep)
    rep = epic_mod.validate(ep, strict=True)
    assert rep.errors == []


def test_dashboard_card_inspector_renders_reclaim_liveness_across_all_14_locales() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed in test environment")

    node_script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}

const byId = new Map();
const makeClassList = (el) => ({
  add: (...cls) => {
    const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
    cls.forEach((c) => s.add(c));
    el.className = Array.from(s).join(" ");
  },
  remove: (...cls) => {
    const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
    cls.forEach((c) => s.delete(c));
    el.className = Array.from(s).join(" ");
  },
  toggle: (c, force) => {
    const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
    const next = force === undefined ? !s.has(c) : Boolean(force);
    if (next) s.add(c); else s.delete(c);
    el.className = Array.from(s).join(" ");
    return next;
  },
  contains: (c) => String(el.className || "").split(/\s+/).filter(Boolean).includes(c),
});
const makeEl = (tag, props = {}) => {
  let htmlBuf = "";
  const el = {
    tagName: String(tag).toUpperCase(),
    id: props.id || "",
    className: props.className || "",
    hidden: Boolean(props.hidden),
    open: false,
    value: "",
    checked: false,
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) {
      htmlBuf = String(val == null ? "" : val);
      for (const m of htmlBuf.matchAll(/\bid="([^"]+)"/g)) {
        if (!byId.has(m[1])) makeEl("div", { id: m[1] });
      }
    },
    textContent: "",
    title: "",
    placeholder: "",
    children: [],
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    scrollTop: 0,
    setAttribute(k, v) {
      this.attrs[k] = String(v);
      if (k === "id") { this.id = String(v); byId.set(this.id, this); }
      if (k === "lang") this.lang = String(v);
      if (k === "dir") this.dir = String(v);
    },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    remove() { if (this.id) byId.delete(this.id); },
    insertBefore(c) { this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    addEventListener() {},
    showModal() { this.open = true; },
    close() { this.open = false; },
    focus() {},
    scrollIntoView() {},
    closest() { return null; },
    querySelectorAll() { return []; },
    querySelector(sel) {
      if (typeof sel === "string" && sel.startsWith("#")) return byId.get(sel.slice(1)) || null;
      return null;
    },
    getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600 }; },
  };
  Object.assign(el, props);
  el.classList = makeClassList(el);
  if (el.id) byId.set(el.id, el);
  return el;
};

const root = makeEl("html", { lang: "en-US", dir: "ltr" });
const body = makeEl("body");
root.appendChild(body);
const metaTheme = makeEl("meta", { name: "color-scheme", content: "system" });
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "board"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
}
tabsBar.appendChild(navTabs);
tabsBar.appendChild(makeEl("button", { id: "tabCollapseAllBtn" }));
tabsBar.appendChild(makeEl("button", { id: "popoutTabBtn" }));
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
  if (!byId.has(id)) body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
}

const cardFrontMatterMd = [
  "---",
  "id: S1-01",
  "title: Reclaimed Sleeping Card",
  "status: todo",
  'reclaim_liveness: {"presence_age_minutes": 42.5, "transcript_age_seconds": 900.0, "pid_alive": true, "dirty": false, "owner_state_hint": "sleeping", "claim_epoch": 2}',
  "---",
  "",
  "## History",
  "- 2026-12-13 05:00 ET: in_progress -> todo ([reclaimed by coordinator: idle; claim_epoch 1 -> 2] [liveness: owner_state=sleeping; presence_age_minutes=42.5; transcript_age_seconds=900.0; pid_alive=true; dirty=false])",
].join("\n");

const cardHistoryOnlyMd = [
  "---",
  "id: S1-02",
  "title: Reclaimed Dead Card",
  "status: blocked",
  "---",
  "",
  "## History",
  "- 2026-12-13 05:05 ET: in_progress -> blocked ([reclaimed by coordinator: pid exited; claim_epoch 2 -> 3] [liveness: owner_state=dead; presence_age_minutes=12.0; transcript_age_seconds=null; pid_alive=false; dirty=true])",
].join("\n");

const store = new Map();
const win = {
  location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  localStorage: {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  __EOS_SNAPSHOT__: {
    meta: { repo_id: "demo-repo", repo_name: "Demo Repo", counts: {}, enabled_modules: [] },
    streams: [],
    epics: [],
    items: [
      {
        uid: "EPIC_001_TST/S1-01",
        id: "S1-01",
        item_kind: "card",
        epic_id: "EPIC_001_TST",
        stream_title: "Core",
        title: "Reclaimed Sleeping Card",
        status: "todo",
        effective_status: "ready",
        claimed: false,
        rel_path: "specs/EPIC_001_TST/_cns/work/S1-01.md",
        markdown: cardFrontMatterMd,
      },
      {
        uid: "EPIC_001_TST/S1-02",
        id: "S1-02",
        item_kind: "card",
        epic_id: "EPIC_001_TST",
        stream_title: "Core",
        title: "Reclaimed Dead Card",
        status: "blocked",
        effective_status: "blocked",
        claimed: false,
        rel_path: "specs/EPIC_001_TST/_cns/work/S1-02.md",
        markdown: cardHistoryOnlyMd,
      },
    ],
    decisions: [],
    owner_inbox: [],
    dag: { nodes: [], edges: [] },
    knowledge: { nodes: [], edges: [] },
    audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
  },
  __EOS_RUNTIME__: { live_api: null, writable: false, settings_api: false, csrf_token: null },
  __EOS_I18N_META__: localesMeta,
  __EOS_I18N_EN__: enCatalog,
  __EOS_I18N_BUNDLES__: bundles,
  addEventListener() {},
};
const doc = {
  body,
  documentElement: root,
  title: "",
  hidden: false,
  activeElement: body,
  getElementById: (id) => byId.get(id) || null,
  createElement: (tag) => makeEl(tag),
  querySelector: (sel) => {
    if (sel === 'meta[name="color-scheme"]') return metaTheme;
    if (sel === ".tabs-bar") return tabsBar;
    if (sel === "main.main") return mainEl;
    return null;
  },
  querySelectorAll: () => [],
  addEventListener() {},
};
const sandbox = {
  window: win,
  document: doc,
  navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: win.localStorage,
  history: win.history,
  HTMLDialogElement: function () {},
  AbortController,
  ResizeObserver: class { observe() {} disconnect() {} },
  URL,
  Blob,
  URLSearchParams,
  Intl,
  Map,
  Set,
  Array,
  Object,
  Number,
  String,
  Boolean,
  Math,
  Date,
  RegExp,
  JSON,
  Promise,
  Error,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  requestAnimationFrame: () => 1,
  cancelAnimationFrame: () => {},
  console,
  module: { exports: {} },
};
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);

const app = sandbox.module.exports;
const i18n = app.__EOS_I18N_API__;

async function run() {
  for (const m of localesMeta) {
    await i18n.setLocale(m.code);
    const cat = bundles[m.code];
    app.openItemInspector("EPIC_001_TST/S1-01");
    const html1 = byId.get("inspectorBody").innerHTML;
    assert(html1.includes(cat["inspector.reclaim_liveness_title"]), `Missing title in ${m.code}`);
    assert(html1.includes(cat["inspector.owner_state_sleeping"]), `Missing sleeping hint in ${m.code}`);
    assert(html1.includes(cat["inspector.liveness_pid_alive"]), `Missing pid_alive in ${m.code}`);
    assert(html1.includes(cat["inspector.liveness_tree_clean"]), `Missing clean tree in ${m.code}`);
    if (m.code !== "en") {
      assert(!html1.includes("Reclaim Liveness Telemetry"), `Untranslated English title leaked in ${m.code}`);
    }

    app.openItemInspector("EPIC_001_TST/S1-02");
    const html2 = byId.get("inspectorBody").innerHTML;
    assert(html2.includes(cat["inspector.owner_state_dead"]), `Missing dead hint in ${m.code}`);
    assert(html2.includes(cat["inspector.liveness_pid_exited"]), `Missing pid_exited in ${m.code}`);
    assert(html2.includes(cat["inspector.liveness_tree_dirty"]), `Missing dirty tree in ${m.code}`);
    assert(html2.includes(cat["inspector.liveness_val_unknown"]), `Missing unknown transcript in ${m.code}`);
  }
  console.log("ALL_14_LOCALES_RECLAIM_INSPECTOR_OK");
}
run().catch((err) => { console.error(err); process.exit(1); });
'''
    proc = subprocess.run(
        [node_bin, "-"],
        input=node_script,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "ALL_14_LOCALES_RECLAIM_INSPECTOR_OK" in proc.stdout
