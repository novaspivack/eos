#!/usr/bin/env python3
"""Comprehensive UX & discoverability tests for S2-05 (/cns-autopilot, Autonomy Ladder, Runbook 8, Dashboard Status Digest, Stop-and-Ask, Dry-Run, Zero-Tax Orchestration UI)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for p in (FRAMEWORK, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import install_plugin as install_plugin_mod  # noqa: E402
import streams as streams_mod  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path, name: str = "ux_repo", *, with_autopilot: bool = False) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    install_mod.install(repo, modules=("autopilot",) if with_autopilot else ())
    return repo


def _run_node(script: str) -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed")
    res = subprocess.run(
        [node_bin, "-"],
        input=script,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert res.returncode == 0, f"node exited {res.returncode}:\nSTDERR:\n{res.stderr}\nSTDOUT:\n{res.stdout}"
    return res.stdout


def test_cns_autopilot_plugin_files_frontmatter_budget_and_all_targets_dry_run(tmp_path: Path) -> None:
    """Verify /cns-autopilot skill/command manifests, frontmatter <= 220 & total <= 5000, and 10-target dry-run."""
    ag_skill = ROOT / "plugins" / "antigravity-swarmcns" / "skills" / "cns-autopilot" / "SKILL.md"
    cl_cmd = ROOT / "plugins" / "claude-swarmcns" / "commands" / "cns-autopilot.md"
    ap_skill = ROOT / "plugins" / "agent-plugin" / "skills" / "cns-autopilot" / "SKILL.md"

    for path in (ag_skill, cl_cmd, ap_skill):
        assert path.is_file(), f"Missing /cns-autopilot file: {path}"
        text = path.read_text(encoding="utf-8")
        for tok in ("status", "report", "dry-run", "start", "stop", "pre-flight", "confirmation", "<= 5s"):
            assert tok.lower() in text.lower(), f"{path.name} missing {tok!r}"
        assert any(tok in text.lower() for tok in ("human-only", "human_only", "never bypass", "never auto-bypass"))

    # Concise frontmatter <= 220 chars on both skill manifests
    for skill_path in (ag_skill, ap_skill):
        raw = skill_path.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", raw, re.S)
        assert m is not None, f"Missing YAML frontmatter in {skill_path}"
        fm_chars = len(m.group(1))
        assert fm_chars <= 220, f"{skill_path} frontmatter too large: {fm_chars} chars"
        assert "license: Apache-2.0" in m.group(1)

    # Total Antigravity skill frontmatter <= 5,000 via check_cns_invariants
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_cns_invariants", SCRIPTS / "check_cns_invariants.py")
    assert spec and spec.loader
    inv_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inv_mod)
    budget_errors: list[str] = []
    inv_mod.check_always_on_context_budget(budget_errors, repo_root=ROOT)
    assert not budget_errors, f"Context/frontmatter budget errors: {budget_errors}"

    # Plugin manifests & READMEs reflect 17 slash commands / 18 skills / 81 cos tools / 83 full tools
    ag_readme = (ROOT / "plugins" / "antigravity-swarmcns" / "README.md").read_text(encoding="utf-8")
    assert "/cns-autopilot" in ag_readme
    assert "18" in ag_readme and "17" in ag_readme
    ap_json = json.loads((ROOT / "plugins" / "agent-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert "81" in str(ap_json) and "83" in str(ap_json)
    ap_readme = (ROOT / "plugins" / "agent-plugin" / "README.md").read_text(encoding="utf-8")
    assert "/cns-autopilot" in ap_readme and "18" in ap_readme and "17" in ap_readme

    # Dry-run install across all 10 VALID_TARGETS
    assert len(install_plugin_mod.VALID_TARGETS) == 10
    for target in install_plugin_mod.VALID_TARGETS:
        res = install_plugin_mod.install_plugin(
            target=target,
            prefix=tmp_path / f"prefix_{target}",
            cns_home=tmp_path / f"home_{target}",
            dry_run=True,
        )
        assert res["ok"] is True, f"install_plugin dry-run failed for {target}: {res}"
        assert res["target"] == target


def test_docs_autonomy_ladder_runbook8_and_assistant_sync(tmp_path: Path) -> None:
    """Verify Autonomy Ladder Levels 0-5, Runbook 8, handbooks, FAQ, and $0 Chat Assistant answers."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quickstart = (ROOT / "QUICKSTART.md").read_text(encoding="utf-8")
    faq = (ROOT / "docs" / "FAQ.md").read_text(encoding="utf-8")
    arch = (ROOT / "docs" / "PLATFORM_ARCHITECTURE_MAP.md").read_text(encoding="utf-8")
    hb_ap = (ROOT / "docs" / "handbooks" / "AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md").read_text(encoding="utf-8")
    hb_apl = (ROOT / "docs" / "handbooks" / "AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md").read_text(encoding="utf-8")
    hb_ide = (ROOT / "docs" / "handbooks" / "IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md").read_text(encoding="utf-8")
    hb_wf = (ROOT / "docs" / "handbooks" / "WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md").read_text(encoding="utf-8")

    for doc in (readme, quickstart):
        assert "Choose Your Autonomy Level (Levels 0–5)" in doc
        assert "/cns-autopilot" in doc
        assert "examples/advanced-test-lab/run_lab.py" in doc
        assert "cns_autopilot_report" in doc
        assert "autopilot report" in doc
        assert "`18`" in doc or "18`" in doc
    assert "Runbook 8" in quickstart

    for doc in (faq, arch, hb_ap, hb_apl):
        assert "/cns-autopilot" in doc
        assert "cns_autopilot_report" in doc or "41/41/2/20/82/84" in doc
    assert "/cns-autopilot" in hb_ide
    assert "84" in hb_ide and "18" in hb_ide and "17" in hb_ide
    assert "Zero-Tax" in hb_wf or "Orchestration" in hb_wf
    assert "autopilot report" in hb_ap

    # Verify all 14 i18n front-door files mention run_lab & cns_autopilot_report & /cns-autopilot
    i18n_dir = ROOT / "docs" / "i18n"
    for loc_path in sorted(i18n_dir.glob("*.md")):
        txt = loc_path.read_text(encoding="utf-8")
        assert "/cns-autopilot" in txt, f"{loc_path.name} missing /cns-autopilot"
        assert "cns_autopilot_report" in txt, f"{loc_path.name} missing cns_autopilot_report"
        assert "autopilot report" in txt, f"{loc_path.name} missing autopilot report"

    # $0 Chat Assistant queries
    repo = _init_repo(tmp_path, "assistant_ux")
    snap = streams_mod.collect_repo_snapshot(repo, epic_mod=epic_mod)
    for query, expected_tokens in (
        ("How do I use /cns-autopilot and cns autopilot report?", ["/cns-autopilot", "cns_autopilot_report", "Modules -> Autopilot", "Tier 3"]),
        ("How do the core MCP profile and cns-mcp profiles work?", ["41/41/2/20/82/84"]),
        ("Explain the 4-tier escalation matrix and Status Digest", ["Tier 1", "Tier 3", "Stop-and-Ask", "AUTOPILOT_STATUS.md"]),
        ("What are the Autonomy Levels 0-5?", ["Levels 0–5", "Autopilot Canary"]),
    ):
        res = cns_control.handle_chat_message(repo, snap, query, writable=False)
        reply = res["reply"]
        for tok in expected_tokens:
            assert tok.lower() in reply.lower(), f"Query {query!r} reply missing {tok!r}:\n{reply}"


def _make_ctx(repo: Path, *, writable: bool = True, exclude_private: bool = False) -> cns_site._RepoContext:
    return cns_site._RepoContext(
        repo_id="r1",
        raw_repo_id="r1",
        repo_name="UX Repo",
        repo_root=repo,
        config_path=None,
        extra_streams_path=None,
        exclude_private=exclude_private,
        requested_writable=writable,
        forced_readonly=not writable,
        trust_status="trusted",
        trust_warnings=[],
        csrf_token="tok",
        cache_ttl_seconds=0.0,
        epic_mod=epic_mod,
        is_multi_repo=False,
    )


def test_cns_site_autopilot_report_dry_run_cadence_and_zero_tax_orchestration(tmp_path: Path) -> None:
    """Verify cns_site snapshot, reporting privacy redaction, dry-run preview, cadence validation, and Zero-Tax orchestration."""
    # 1. Clean repo -> Zero-Tax orchestration opted_in=False
    repo = _init_repo(tmp_path, "site_ux", with_autopilot=True)
    ctx = _make_ctx(repo, writable=True, exclude_private=False)
    full_snap = cns_site.site_snapshot(repo, epic_mod=epic_mod)
    orch_clean = full_snap.get("orchestration") or {}
    assert orch_clean.get("opted_in") is False
    assert orch_clean.get("personas") == []
    assert orch_clean.get("teams") == []
    assert orch_clean.get("panels") == []
    assert orch_clean.get("workflows") == []
    assert orch_clean.get("loop_cards") == []

    # 2. Autopilot status payload exposes reporting, escalation_tier, pause/cooloff/frozen flags
    ap_status = cns_site._collect_autopilot_status_payload(ctx)
    assert ap_status["ok"] is True
    assert "reporting" in ap_status
    assert "escalation_tier" in ap_status
    assert "cadence_options" in ap_status

    # 3. Privacy redaction on report payload (exclude_private=True)
    cns_local = repo / ".cns-local"
    cns_local.mkdir(parents=True, exist_ok=True)
    log_row = {
        "schema_version": 1,
        "ts_utc": "2026-12-13T18:00:00Z",
        "event_type": "escalate",
        "state": "paused_awaiting_human",
        "escalation_tier": 3,
        "summary_one_liner": "Blocked on private/secret.md and EPIC_999_PRIV",
        "why_stopped": {"reason": "Failed in .cns-local/secrets/token.json on EPIC_999_PRIV"},
        "what_succeeded": ["S1-01"],
        "question_for_human": "Check /Users/nova/private_dir/key.pem?",
        "resume_command": "python3 cns/epic.py dispatch --epic EPIC_999_PRIV",
        "cards_completed_session": 1,
    }
    (cns_local / "autopilot_status_log.jsonl").write_text(json.dumps(log_row) + "\n", encoding="utf-8")
    (cns_local / "AUTOPILOT_STATUS.md").write_text("# Status\nEPIC_999_PRIV details\n", encoding="utf-8")

    # Configure a private stream + an epic inside it
    priv_dir = repo / "internal" / "private_stream"
    priv_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cns_config.resolve_repo_config_file(repo)
    assert cfg_path is not None
    cfg_raw = cfg_path.read_text(encoding="utf-8")
    cfg_path.write_text(
        cfg_raw
        + "\nstreams:\n  - id: epics\n    label: Epics\n    kind: cns_epics\n    path: specs\n  - id: priv\n    label: Private\n    kind: cns_epics\n    path: internal/private_stream\n    private: true\n",
        encoding="utf-8",
    )
    cns_config.clear_module_hook_cache()

    priv_ctx = _make_ctx(repo, writable=False, exclude_private=True)
    redacted_report = cns_site._collect_autopilot_report_payload(priv_ctx, since="24h", history=5)
    assert redacted_report["ok"] is True
    assert redacted_report["exclude_private"] is True
    serialized_redacted = json.dumps(redacted_report)
    assert ".cns-local/secrets" not in serialized_redacted
    assert "/Users/nova/private_dir" not in serialized_redacted
    assert redacted_report.get("markdown") in (None, "")

    # 4. Dry-run preview payload ($0, non-mutating)
    dry_res = cns_site._collect_autopilot_dry_run_payload(priv_ctx, profile_name="basic")
    assert dry_res["ok"] is True
    assert dry_res["dry_run"] is True
    assert dry_res["module_installed"] is True
    if isinstance(dry_res.get("budget"), dict):
        assert dry_res["budget"].get("redacted") is True

    # 5. Reporting cadence config validation & persistence roundtrip
    repo_cfg = cns_config.load_repo_config(repo_root=repo)
    repo_cfg.setdefault("autopilot", {})["reporting"] = {"schedule": "hourly", "on_blocker_or_question": True}
    assert cns_config.validate_autopilot_reporting_config(repo_cfg) == []
    clamped = cns_config.load_autopilot_reporting_config(repo_cfg)
    assert clamped["schedule"] == "hourly"
    repo_cfg["autopilot"]["reporting"] = {"schedule": "every_minute"}
    assert cns_config.validate_autopilot_reporting_config(repo_cfg)

    # 6. Opted-in 4-Layer Orchestration snapshot + privacy filtering
    ep_dir = repo / "specs" / "EPIC_001_UX"
    (ep_dir / "_cns" / "work").mkdir(parents=True, exist_ok=True)
    (ep_dir / "_cns" / "EPIC.md").write_text(
        "---\n"
        "id: EPIC_001_UX\n"
        "title: Public Panel Epic\n"
        "status: active\n"
        "panel_type: dialectical_panel\n"
        "panel_format: open_dialectic\n"
        "human_role: chair\n"
        "turn_mode: interactive\n"
        "team: core_builders\n"
        "---\n\n# Master\n",
        encoding="utf-8",
    )
    (ep_dir / "_cns" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: Dialectical design review\n"
        "status: in_progress\n"
        "persona: critic_ro\n"
        "team: core_builders\n"
        "panel_type: dialectical_panel\n"
        "workflow: design_review\n"
        "loop_contract:\n"
        "  max_iterations: 4\n"
        "  iteration: 2\n"
        "  status: running\n"
        "---\n\n## Panel Notes\nRound 1 converged on read-only containment.\n",
        encoding="utf-8",
    )
    priv_ep = priv_dir / "EPIC_002_SEC"
    (priv_ep / "_cns" / "work").mkdir(parents=True, exist_ok=True)
    (priv_ep / "_cns" / "EPIC.md").write_text(
        "---\n"
        "id: EPIC_002_SEC\n"
        "title: Private Panel\n"
        "status: active\n"
        "panel_type: secret_panel\n"
        "---\n\n# Secret\n",
        encoding="utf-8",
    )
    (priv_ep / "_cns" / "work" / "S2-01.md").write_text(
        "---\n"
        "id: S2-01\n"
        "title: Private loop\n"
        "status: ready\n"
        "workflow: private_flow\n"
        "---\n\n## Panel Notes\nSecret panel notes.\n",
        encoding="utf-8",
    )
    cfg_path.write_text(
        cfg_raw
        + "\nstreams:\n  - id: epics\n    label: Epics\n    kind: cns_epics\n    path: specs\n  - id: priv\n    label: Private\n    kind: cns_epics\n    path: internal/private_stream\n    private: true\n"
        + "personas:\n  critic_ro:\n    role: Read-Only Critic\n    can_edit_code: false\n    allowed_write_paths: []\n"
        + "  secret_persona:\n    role: Private Reviewer\n    can_edit_code: false\n    private: true\n"
        + "teams:\n  core_builders:\n    title: Core Builders\n    lead: human:nova\n    members:\n      - human:nova\n      - critic_ro\n    default_workflow: design_review\n"
        + "workflows:\n  design_review:\n    title: Design Review\n    stages: [draft, panel, verify]\n",
        encoding="utf-8",
    )
    cns_config.clear_module_hook_cache()

    snap_pub = cns_site.site_snapshot(repo, epic_mod=epic_mod, exclude_private=True)
    orch_pub = snap_pub["orchestration"]
    assert orch_pub["opted_in"] is True
    persona_names = [p["name"] for p in orch_pub["personas"]]
    assert "critic_ro" in persona_names
    assert "secret_persona" not in persona_names
    critic = next(p for p in orch_pub["personas"] if p["name"] == "critic_ro")
    assert critic["can_edit_code"] is False
    team = next(t for t in orch_pub["teams"] if t["name"] == "core_builders")
    assert "human:nova" in team["human_seats"]
    panel_ids = [pn["id"] for pn in orch_pub["panels"]]
    assert "S1-01" in panel_ids
    assert "S2-01" not in panel_ids
    wf_names = [w["name"] for w in orch_pub["workflows"]]
    assert "design_review" in wf_names
    assert "private_flow" not in wf_names
    assert any(lc["id"] == "S1-01" and lc["iteration"] == 2 and lc["max_iterations"] == 4 for lc in orch_pub["loop_cards"])
    pub_card = next(it for it in snap_pub["items"] if it["id"] == "S1-01")
    assert pub_card.get("persona") == "critic_ro"
    assert pub_card.get("persona_can_edit_code") is False
    assert pub_card.get("is_panel") is True


def test_dashboard_autopilot_status_digest_stop_banner_dry_run_and_zero_tax_orchestration_vm() -> None:
    """Verify Node VM DOM rendering (no createTextNode) for Status Digest, Stop-and-Ask, Dry-Run, Zero-Tax Orchestration, and RTL."""
    out = _run_node(
        """
        const fs = require("fs");
        const vm = require("vm");
        const assert = require("assert");

        const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
        const bundles = {};
        for (const loc of localesMeta) {
          bundles[loc.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${loc.code}.json`, "utf8"));
        }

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
        const docEl = makeEl("html");
        const mainEl = makeEl("main");
        const snapEmpty = {
          meta: { repo_id: "r1", repo_name: "Repo 1", counts: {}, enabled_modules: ["autopilot"] },
          epics: [],
          items: [],
          board: { messages: [], presence: [] },
          orchestration: { opted_in: false, personas: [], teams: [], panels: [], workflows: [], loop_cards: [] },
        };
        const sandbox = {
          window: {
            location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
            history: { replaceState() {} },
            localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
            matchMedia: () => ({ matches: false, addEventListener() {} }),
            __EOS_SNAPSHOT__: snapEmpty,
            __EOS_RUNTIME__: {
              live_api: "/api/snapshot.json",
              writable: true,
              autopilot_status_api: "/api/autopilot/status",
              autopilot_report_api: "/api/autopilot/report",
              autopilot_dry_run_api: "/api/autopilot/dry-run",
              autopilot_reporting_cadence_api: "/api/autopilot/reporting-cadence",
              autopilot_kill_switch_api: "/api/autopilot/kill-switch",
              governance_freeze_api: "/api/governance/freeze",
              csrf_token: "tok",
            },
            __EOS_I18N_META__: localesMeta,
            __EOS_I18N_EN__: bundles.en,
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

        // 1. Zero-Tax: orchestration module is NOT surfaced when unused
        assert.strictEqual(app.isOrchestrationSurfaced(snapEmpty), false);
        assert.strictEqual(app.getEnabledModules().includes("orchestration"), false);
        const plainCardHtml = app.renderKanbanCard({ uid: "E1/C1", id: "C1", title: "Plain task", status: "ready" });
        assert(!plainCardHtml.includes("orch-badge-containment"));

        // 2. Modules -> Autopilot renders Status Digest, 4-Part Stop-and-Ask banner, unified pills, Cadence selector, Dry-Run Preview
        const apPayload = {
          ok: true,
          status: "paused_awaiting_human",
          escalation_tier: 3,
          autopilot_frozen: true,
          canary_active: true,
          cooloff_active: true,
          board_paused: false,
          quarantined_cards: ["EPIC_001/S1-02"],
          why_stopped: { reason: "Waiting on staging token" },
          what_succeeded: ["S1-01"],
          question_for_human: "Approve canary wave 2?",
          resume_command: "python3 cns/epic.py dispatch --epic EPIC_001 --unfreeze",
          reporting: {
            state: "paused_awaiting_human",
            escalation_tier: 3,
            summary_one_liner: "Wave 1 paused after 1 card passed.",
            progress_since_last_report: { cards_completed_session: 1, cards_in_progress: 0, cards_held_blocked: 1, cards_remaining_ready: 2 },
            config: { schedule: "hourly", custom_minutes: 60 },
            history: [{ state: "paused_awaiting_human", ts_utc: "2026-12-13T18:00:00Z", summary_one_liner: "Paused for token" }],
          },
          kill_switch: { active: false },
          budget: { spent_usd: 1.5, cap_usd: 5.0, ratio: 0.3, pct: 30.0, spend_band: "green", action: "continue" },
          agents: [],
          reflex: { config: { rules_count: 0, enabled_rules_count: 0 }, rules: [], counters: {} },
          skills: { admitted_count: 0, verified_count: 0, quarantined_count: 0, tampered_count: 0, verified_ids: [], tampered: [], admitted_skills: [], observations: [] },
          ledger: { total_wins: 1, total_losses: 0, win_rate: 1.0, recent: [] },
          profiles: [],
        };
        app.state.autopilotDryRunData = {
          ok: true,
          dry_run: true,
          dispatched: [{ card_uid: "EPIC_001/S1-03", outcome: "would_dispatch", reason: "<img src=x onerror=alert(1)>" }],
        };
        const apHtml = app.renderAutopilotModuleBody(apPayload);
        assert(apHtml.includes("id=\\"apStopAndAskBanner\\""));
        assert(apHtml.includes("Waiting on staging token"));
        assert(apHtml.includes("Approve canary wave 2?"));
        assert(apHtml.includes("id=\\"apCopyResumeBtn\\""));
        assert(apHtml.includes("id=\\"apStatusDigestCard\\""));
        assert(apHtml.includes("Wave 1 paused after 1 card passed."));
        assert(apHtml.includes("id=\\"apCadenceSelect\\""));
        assert(apHtml.includes('<span class="pill pill-mono">' + bundles.en["autopilot.cadence_hourly"] + '</span>'));
        assert(!apHtml.includes('<span class="pill pill-mono">hourly</span>'));
        assert(apHtml.includes("id=\\"apUnfreezeBtn\\""));
        assert(apHtml.includes("id=\\"apDryRunPreviewBox\\""));
        assert(!apHtml.includes("<img src=x onerror=alert(1)>"));
        assert(apHtml.includes("&lt;img src=x onerror=alert(1)&gt;"));

        // 3. Opt-in Orchestration UI + Card badges + RTL (ar & he)
        const orchData = {
          opted_in: true,
          personas: [{ name: "critic_ro", role: "Read-Only Critic", can_edit_code: false, allowed_write_paths: [], recommended_model_tier: "strong" }],
          teams: [{ name: "core_builders", title: "Core Builders", members: ["human:nova", "critic_ro"], default_workflow: "design_review" }],
          panels: [{ uid: "E1/S1-01", id: "S1-01", title: "Arch Debate", status: "in_progress", panel_type: "dialectical_panel", panel_format: "open_dialectic", human_role: "chair", turn_mode: "interactive", notes_excerpt: "Consensus reached." }],
          workflows: [{ name: "design_review", title: "Design Review", stages: ["draft", "panel", "verify"] }],
          loop_cards: [{ uid: "E1/S1-01", id: "S1-01", title: "Arch Debate", status: "in_progress", iteration: 2, max_iterations: 4, loop_status: "running" }],
        };
        assert.strictEqual(app.isOrchestrationSurfaced({ orchestration: orchData }), true);
        const orchHtml = app.renderOrchestrationModuleBody(orchData);
        assert(orchHtml.includes("orch-badge-containment"));
        assert(orchHtml.includes("orch-badge-human"));
        assert(orchHtml.includes("human:nova"));
        assert(orchHtml.includes("Consensus reached."));
        assert(orchHtml.includes("2 / 4"));

        const roCardHtml = app.renderKanbanCard({
          uid: "E1/S1-01",
          id: "S1-01",
          title: "Dialectical card",
          status: "in_progress",
          persona: "critic_ro",
          persona_can_edit_code: false,
          team: "core_builders",
          is_panel: true,
          loop_contract: { iteration: 2, max_iterations: 4, status: "running" },
        });
        assert(roCardHtml.includes("orch-badge-containment"));
        assert(roCardHtml.includes("critic_ro"));

        (async () => {
          for (const rtlLocale of ["ar", "he"]) {
            await app.setLocale(rtlLocale, { persist: false, broadcast: false, silent: true });
            const rtlAp = app.renderAutopilotModuleBody(apPayload);
            const rtlOrch = app.renderOrchestrationModuleBody(orchData);
            assert(!rtlAp.includes("autopilot.stop_title"), `Raw key in ${rtlLocale} autopilot`);
            assert(rtlAp.includes('<span class="pill pill-mono">' + bundles[rtlLocale]["autopilot.cadence_hourly"] + '</span>'), `Expected localized cadence pill in ${rtlLocale}`);
            assert(!rtlAp.includes('<span class="pill pill-mono">hourly</span>'), `Raw hourly leaked in ${rtlLocale}`);
            assert(!rtlOrch.includes("orchestration.readonly_containment"), `Raw key in ${rtlLocale} orchestration`);
          }
          console.log("UX_DISCOVERABILITY_VM_OK");
        })().catch((err) => {
          console.error(err);
          process.exit(1);
        });
        """
    )
    assert "UX_DISCOVERABILITY_VM_OK" in out
