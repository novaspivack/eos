"""Regression tests for BUG-006: kill-switch clear board-pause visibility, topbar pill visibility, and doc/$0 assistant sync."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import streams as streams_mod  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path, name: str = "ks_repo", *, multi_user: bool = False) -> Path:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    (repo / "cns").mkdir()
    if multi_user:
        cfg_text = (
            "repo_id: multi-ks-test\n"
            "team:\n"
            "  mode: multi_user\n"
            "  leader: alice\n"
            "  members:\n"
            "    - handle: alice\n"
            "      uid: uid-alice\n"
            "      role: leader\n"
            "    - handle: bob\n"
            "      uid: uid-bob\n"
            "      role: contributor\n"
        )
    else:
        cfg_text = "repo_id: solo-ks-test\n"
    (repo / "cns" / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")
    (repo / "README.md").write_text("# Test\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init")
    return repo


def _run_cli(repo: Path, args: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), *args],
        cwd=str(repo),
        env=merged_env,
        capture_output=True,
        text=True,
    )


def test_clear_kill_switch_reports_board_paused_and_warns_on_cli(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "solo_warn")

    trg = cns_board.trigger_kill_switch(
        repo,
        actor="owner",
        reason="Runaway loop",
        terminate_processes=False,
    )
    assert trg["active"] is True
    assert trg["board_paused"] is True

    # Default clear leaves board paused and surfaces board_paused + board_pause_reason
    cleared = cns_board.clear_kill_switch(repo, actor="owner", reason="Loop stopped")
    assert cleared["active"] is False
    assert cleared["board_paused"] is True
    assert cleared["board_pause_reason"] == "KILL-SWITCH: Runaway loop"
    assert cleared["board_unpaused"] is False

    # Re-trigger and test CLI text warning with 1-line `cns board resume`
    cns_board.trigger_kill_switch(
        repo,
        actor="owner",
        reason="Second halt",
        terminate_processes=False,
    )
    proc = _run_cli(repo, ["kill-switch", "clear", "--actor", "owner", "--reason", "Checked", "--repo", str(repo)])
    assert proc.returncode == 0, proc.stderr
    assert "KILL-SWITCH CLEARED" in proc.stdout
    assert "board_paused=True" in proc.stdout
    assert "WARNING:" in proc.stdout
    assert "cns board resume" in proc.stdout
    assert cns_board.get_control_state(repo)["paused"] is True


def test_clear_kill_switch_unpause_board_resumes_killswitch_only_and_preserves_manual_pause(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "solo_unpause")

    # 1. Trigger kill-switch and clear with --unpause-board via CLI
    cns_board.trigger_kill_switch(
        repo,
        actor="owner",
        reason="Budget guard",
        terminate_processes=False,
    )
    proc = _run_cli(
        repo,
        [
            "kill-switch",
            "clear",
            "--actor",
            "owner",
            "--reason",
            "Ready to resume",
            "--unpause-board",
            "--repo",
            str(repo),
            "--json",
        ],
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["active"] is False
    assert data["board_paused"] is False
    assert data["board_pause_reason"] == ""
    assert data["board_unpaused"] is True
    assert cns_board.get_control_state(repo)["paused"] is False

    # 2. Manual non-kill-switch pause must NOT be silently lifted by unpause_board=True
    cns_board.pause_board(repo, message="Manual maintenance hold", by="owner")
    cleared_manual = cns_board.clear_kill_switch(
        repo,
        actor="owner",
        reason="Clearing stale state",
        unpause_board=True,
    )
    assert cleared_manual["active"] is False
    assert cleared_manual["board_paused"] is True
    assert cleared_manual["board_pause_reason"] == "Manual maintenance hold"
    assert cleared_manual["board_unpaused"] is False


def test_clear_kill_switch_unpause_board_enforces_multi_user_leader_rbac(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "multi_rbac", multi_user=True)
    # Register local users in user registry so handles resolve cleanly
    cns_board.trigger_kill_switch(
        repo,
        actor="alice",
        reason="Multi-user incident",
        terminate_processes=False,
    )

    # Contributor bob CANNOT bypass RBAC with --unpause-board
    with pytest.raises(cns_board.BoardPolicyError, match="Only team leader"):
        cns_board.clear_kill_switch(repo, actor="bob", reason="try bypass", unpause_board=True)

    # Fail-closed: kill-switch and board pause remain active after rejected RBAC attempt
    assert cns_board.get_kill_switch_state(repo)["active"] is True
    assert cns_board.get_control_state(repo)["paused"] is True

    # CLI also exits non-zero for contributor
    bad_cli = _run_cli(
        repo,
        ["kill-switch", "clear", "--actor", "bob", "--reason", "try bypass", "--unpause-board", "--repo", str(repo)],
    )
    assert bad_cli.returncode != 0
    assert "leader" in bad_cli.stderr.lower()
    assert cns_board.get_kill_switch_state(repo)["active"] is True
    assert cns_board.get_control_state(repo)["paused"] is True

    # Leader alice CAN clear + unpause cleanly
    good_cli = _run_cli(
        repo,
        [
            "kill-switch",
            "clear",
            "--actor",
            "alice",
            "--reason",
            "Leader resolved",
            "--unpause-board",
            "--repo",
            str(repo),
            "--json",
        ],
    )
    assert good_cli.returncode == 0, good_cli.stderr
    res = json.loads(good_cli.stdout)
    assert res["active"] is False
    assert res["board_paused"] is False
    assert res["board_unpaused"] is True


def test_app_js_autopilot_pill_visible_on_stopped_paused_frozen_and_silent_when_idle() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")

    script = """
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));

const byId = new Map();
const makeEl = (tag, id) => {
  const classes = new Set();
  const el = {
    tagName: String(tag || "div").toUpperCase(),
    id: id || "",
    hidden: false,
    textContent: "",
    innerHTML: "",
    children: [],
    dataset: {},
    style: {},
    classList: {
      add: (...c) => c.forEach((x) => classes.add(x)),
      remove: (...c) => c.forEach((x) => classes.delete(x)),
      toggle: (x, force) => {
        const on = force === undefined ? !classes.has(x) : Boolean(force);
        if (on) classes.add(x); else classes.delete(x);
        return on;
      },
      contains: (x) => classes.has(x),
    },
    setAttribute() {},
    getAttribute() { return null; },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { this.children = this.children.filter((x) => x !== c); },
    addEventListener() {},
    remove() { if (this.id) byId.delete(this.id); },
    insertBefore(c) { this.children.push(c); return c; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
  };
  if (id) byId.set(id, el);
  return el;
};

const pillEl = makeEl("button", "autopilotStatusPill");
const docEl = makeEl("html");

// Minimal DOM stub intentionally omits document.createTextNode
const sandbox = {
  window: {
    location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: { meta: { repo_id: "r1", enabled_modules: [], autopilot_enabled: false, governance_configured: false }, epics: [], items: [] },
    __EOS_RUNTIME__: { autopilot_status_api: "/api/autopilot/status", autopilot_enabled: false, governance_configured: false },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: enCatalog,
    __EOS_I18N_BUNDLES__: { en: enCatalog },
    addEventListener() {},
  },
  document: {
    documentElement: docEl,
    body: makeEl("body"),
    getElementById: (id) => byId.get(id) || makeEl("div", id),
    createElement: (t) => makeEl(t),
    querySelector: () => makeEl("div"),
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

// 1. Zero-Tax silence when unconfigured & idle
assert.strictEqual(app.isAutopilotSurfaced(), false);
app.syncAutopilotControlPill();
assert.strictEqual(pillEl.hidden, true);

// 2. Idle enabled green with spent=0 & agents=0 stays hidden
sandbox.window.__EOS_RUNTIME__.autopilot_enabled = true;
app.state.autopilotData = {
  ok: true,
  status: "idle",
  kill_switch: { active: false },
  budget: { spent_usd: 0, spend_band: "green", action: "allow_full" },
  agents: [],
};
app.syncAutopilotControlPill();
assert.strictEqual(pillEl.hidden, true);

// 3. stopped_breaker visible even when spent==0 and agents==0
app.state.autopilotData = {
  ok: true,
  status: "stopped_breaker",
  why_stopped: "consecutive_failure_fuse",
  kill_switch: { active: false },
  budget: { spent_usd: 0, spend_band: "green", action: "allow_full" },
  agents: [],
};
app.syncAutopilotControlPill();
assert.strictEqual(pillEl.hidden, false);
assert.strictEqual(pillEl.classList.contains("is-red"), true);

// 4. paused_awaiting_human visible even when spent==0 and agents==0
app.state.autopilotData = {
  ok: true,
  status: "paused_awaiting_human",
  kill_switch: { active: false },
  budget: { spent_usd: 0, spend_band: "green", action: "allow_full" },
  agents: [],
};
app.syncAutopilotControlPill();
assert.strictEqual(pillEl.hidden, false);
assert.strictEqual(pillEl.classList.contains("is-amber"), true);

// 5. frozen via governanceData.freeze.frozen even when autopilotData is null and spent==0
app.state.autopilotData = null;
app.state.governanceData = { freeze: { frozen: true } };
app.syncAutopilotControlPill();
assert.strictEqual(pillEl.hidden, false);
assert.strictEqual(pillEl.classList.contains("is-orange"), true);

// 6. frozen via autopilotData.status === "frozen" with spent==0 and agents==0
app.state.governanceData = null;
app.state.autopilotData = {
  ok: true,
  status: "frozen",
  kill_switch: { active: false },
  budget: { spent_usd: 0, spend_band: "green", action: "allow_full" },
  agents: [],
};
app.syncAutopilotControlPill();
assert.strictEqual(pillEl.hidden, false);
assert.strictEqual(pillEl.classList.contains("is-orange"), true);

console.log("PILL_VISIBILITY_OK");
"""
    proc = subprocess.run(
        [node, "-e", script],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    assert "PILL_VISIBILITY_OK" in proc.stdout


def test_docs_faq_and_handbooks_counts_and_brand_sync() -> None:
    faq = (ROOT / "docs" / "FAQ.md").read_text(encoding="utf-8")
    assert "(`/cns`, `/cns-status`" in faq
    assert "(`/eos`" not in faq
    assert "35/35/2/20/71/73" in faq
    assert "`73` typed tools" in faq
    assert "`69` offline tools" in faq
    assert "examples/advanced-test-lab/run_lab.py" in faq
    assert "--unpause-board" in faq

    tpl_hb = (ROOT / "docs" / "handbooks" / "TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md").read_text(encoding="utf-8")
    assert "(`13` Built-In Roles)" in tpl_hb
    assert "`product_designer`" in tpl_hb
    assert "specs/**/evidence/**" in tpl_hb
    assert "specs/**/reports/**" in tpl_hb

    wf_hb = (ROOT / "docs" / "handbooks" / "WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md").read_text(encoding="utf-8")
    assert "required to run SwarmCNS" in wf_hb
    assert "`13` built-in" in wf_hb
    assert "`5` built-in" in wf_hb
    assert "(`13` Built-In)" in wf_hb
    assert '"specs/**/evidence/**"' in wf_hb
    assert '"specs/**/reports/**"' in wf_hb
    assert "D-20261213-04" in wf_hb

    ap_hb = (ROOT / "docs" / "handbooks" / "AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md").read_text(encoding="utf-8")
    for legacy in ("eos acp serve", "eos mcp serve", "[eos reflex]", "[eos kill-switch]", "All 15 bundled", "`63` total"):
        assert legacy not in ap_hb, f"Stale token {legacy!r} in AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md"
    assert "All 18 bundled SwarmCNS skills" in ap_hb
    assert "35/35/2/20/71/73" in ap_hb
    assert "--unpause-board" in ap_hb

    ide_hb = (ROOT / "docs" / "handbooks" / "IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md").read_text(encoding="utf-8")
    for legacy in ("`/eos`", "/eos ", "eos-clinerules", "eos-roo-rules", "the `eos` plugin"):
        assert legacy not in ide_hb, f"Stale token {legacy!r} in IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md"
    assert "full` 73 tools" in ide_hb

    apl_hb = (ROOT / "docs" / "handbooks" / "AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md").read_text(encoding="utf-8")
    assert "eos mandate simulate" not in apl_hb
    assert "D-20261213-04" in apl_hb
    assert "65 Lean 4 modules (`569` public theorems)" in apl_hb


def test_assistant_knowledge_and_chat_cover_autonomy_levels_test_lab_and_envelope(tmp_path: Path) -> None:
    knowledge = (FRAMEWORK / "CNS_ASSISTANT_KNOWLEDGE.md").read_text(encoding="utf-8")
    for tok in (
        "Levels 0–5",
        "D-20261213-04",
        "examples/advanced-test-lab/",
        "--unpause-board",
        "`69` offline tools",
    ):
        assert tok in knowledge, f"CNS_ASSISTANT_KNOWLEDGE.md missing {tok!r}"

    repo = _init_repo(tmp_path, "chat_ap2")
    snap = streams_mod.collect_repo_snapshot(repo, epic_mod=epic_mod)

    res_aut = cns_control.handle_chat_message(
        repo,
        snap,
        "What autonomy level should I pick and how do I start Autopilot safely?",
        writable=False,
    )
    assert res_aut["provider"] == "local"
    for tok in ("Level 0", "Level 3", "Level 5", "examples/advanced-test-lab/run_lab.py", "--once"):
        assert tok in res_aut["reply"], f"Autonomy reply missing {tok!r}: {res_aut['reply']}"

    res_env = cns_control.handle_chat_message(
        repo,
        snap,
        "How does D-20261213-04 non-code persona L1/L2 envelope work for technical_writer?",
        writable=False,
    )
    assert res_env["provider"] == "local"
    for tok in ("L3_spec_and_backlog", "is_persona_non_code_deliverable_path", "specs/**/evidence/**", "technical_writer"):
        assert tok in res_env["reply"], f"Envelope reply missing {tok!r}: {res_env['reply']}"

    res_ks = cns_control.handle_chat_message(
        repo,
        snap,
        "How does kill-switch clear work?",
        writable=False,
    )
    assert res_ks["provider"] == "local"
    for tok in ("board_paused", "cns board resume", "--unpause-board", "Leader RBAC"):
        assert tok in res_ks["reply"], f"Kill-switch reply missing {tok!r}: {res_ks['reply']}"
