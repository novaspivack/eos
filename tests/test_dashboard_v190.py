"""Comprehensive integration tests for EOS v1.9.0 Dashboard UX, Governance APIs, Flight Recorder, Rollback, and IDE-21 Hybrid Chat."""

from __future__ import annotations

import io
import json
import os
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

import cns_chat_store  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_mandates  # noqa: E402
import cns_remote_transport  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import cns_board  # noqa: E402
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
    monkeypatch.delenv("CNS_CHAT_PROVIDER", raising=False)
    monkeypatch.delenv("CNS_CHAT_MODEL", raising=False)
    monkeypatch.delenv("CNS_CHAT_BASE_URL", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    cns_mandates._GOV_CACHE.clear()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "repo-v19") -> Path:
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


def _create_epic_with_cards(repo: Path, epic_id: str = "EPIC_001_TST", *, rel_parent: str = "epics", private_epic_md: bool = False) -> Path:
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

    # S1-01 (ready, unclaimed)
    (ep_dir / "_eos" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "stage: S1\n"
        "title: Ready card one\n"
        "status: todo\n"
        "priority: 2\n"
        "---\n\n"
        "## Acceptance\n- Works\n",
        encoding="utf-8",
    )
    # S1-02 (claimed, locked)
    (ep_dir / "_eos" / "work" / "S1-02.md").write_text(
        "---\n"
        "id: S1-02\n"
        "stage: S1\n"
        "title: Claimed card two\n"
        "status: in_progress\n"
        "claimed: true\n"
        "claimed_by: worker-alpha\n"
        "priority: 1\n"
        "---\n\n"
        "## Acceptance\n- Locked\n",
        encoding="utf-8",
    )
    # S1-03 (held, mentions recall, unclaimed)
    (ep_dir / "_eos" / "work" / "S1-03.md").write_text(
        "---\n"
        "id: S1-03\n"
        "stage: S1\n"
        "title: Investigate recall cache indexing\n"
        "status: todo\n"
        "hold: true\n"
        "hold_reason: Waiting on schema approval\n"
        "priority: 3\n"
        "awaiting: owner\n"
        "---\n\n"
        "## Acceptance\n- Check recall notes\n",
        encoding="utf-8",
    )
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
    head, _, body = resp_raw.partition(b"\r\n\r\n")
    status_line = head.splitlines()[0].decode("ascii")
    status_code = int(status_line.split()[1])
    text = body.decode("utf-8", errors="replace")
    try:
        return status_code, json.loads(text)
    except json.JSONDecodeError:
        return status_code, text


def _run_app_js_vm(script_tail: str) -> Any:
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary not installed in test environment")
    app_js = str(ASSETS_DIR / "app.js")
    en_json = str(I18N_DIR / "en.json")
    js = (
        f"const fs = require('fs');\n"
        f"const vm = require('vm');\n"
        f"const en = JSON.parse(fs.readFileSync({json.dumps(en_json)}, 'utf8'));\n"
        f"const code = fs.readFileSync({json.dumps(app_js)}, 'utf8');\n"
        f"{script_tail}\n"
    )
    proc = subprocess.run([node, "-e", js], capture_output=True, text=True, check=True)
    return json.loads(proc.stdout.strip())


# ---------------------------------------------------------------------------
# 1. Zero-Tax Defaults & v1.8.0 Leaks Fixed + Graph Edge Style
# ---------------------------------------------------------------------------


def test_zero_tax_runtime_defaults_and_node_vm_gating(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo)

    snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)
    assert snap["meta"]["autopilot_enabled"] is False
    assert snap["meta"]["governance_configured"] is False
    assert snap["meta"]["pending_human_decisions"] == 0

    html_doc = cns_site.render_site_html(
        snap,
        live_api_url="/api/snapshot.json",
        writable=True,
        csrf_token="tok",
    )
    m = __import__("re").search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_doc)
    assert m is not None
    rt = json.loads(m.group(1))
    assert rt["autopilot_enabled"] is False
    assert rt["governance_configured"] is False
    assert rt["pending_human_decisions"] == 0
    assert rt["governance_state_api"] == "/api/governance/state"
    assert rt["governance_setup_api"] == "/api/governance/setup"
    assert rt["decision_rollback_api"] == "/api/decisions/rollback"

    # Node VM check: zero-tax unopted-in vs opted-in / kill-switch / managed agents
    vm_out = _run_app_js_vm(
        """
        const ctx1 = {
          window: {
            __EOS_SNAPSHOT__: { meta: { enabled_modules: [], autopilot_enabled: false, governance_configured: false, pending_human_decisions: 0 }, items: [], epics: [] },
            __EOS_RUNTIME__: { autopilot_status_api: '/api/autopilot/status', autopilot_enabled: false, governance_configured: false, pending_human_decisions: 0 },
            __EOS_I18N_EN__: en,
          },
          module: { exports: {} },
        };
        ctx1.global = ctx1;
        vm.runInNewContext(code, ctx1);
        const api = ctx1.module.exports;
        const unoptedMods = api.getEnabledModules();
        const unoptedSurfaced = api.isAutopilotSurfaced();
        const unoptedGov = api.isGovernanceOptedIn();

        // Opt-in via governance_configured
        ctx1.window.__EOS_RUNTIME__.governance_configured = true;
        const optedGov = api.isGovernanceOptedIn();

        // Surface autopilot via autopilot_enabled
        ctx1.window.__EOS_RUNTIME__.autopilot_enabled = true;
        const apMods = api.getEnabledModules();
        const apSurfaced = api.isAutopilotSurfaced();

        console.log(JSON.stringify({
          unoptedMods,
          unoptedSurfaced,
          unoptedGov,
          optedGov,
          apMods,
          apSurfaced,
          governsColor: api.REASON_COLORS.governs || null,
          governsDash: api.REASON_DASH.governs || null,
        }));
        """
    )
    assert "autopilot" not in vm_out["unoptedMods"]
    assert vm_out["unoptedSurfaced"] is False
    assert vm_out["unoptedGov"] is False
    assert vm_out["optedGov"] is True
    assert "autopilot" in vm_out["apMods"]
    assert vm_out["apSurfaced"] is True
    assert vm_out["governsColor"]
    assert vm_out["governsDash"]


# ---------------------------------------------------------------------------
# 2. All 10 Governance, Policy Studio, Flight Recorder, Rollback & Stall APIs
# ---------------------------------------------------------------------------


def test_governance_setup_freeze_canary_proposals_and_flight_recorder_api(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo)

    ro_server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic_mod)
    wr_server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        # 1. Read-only POST rejected cleanly across all new endpoints
        for route in (
            "/api/governance/setup",
            "/api/governance/freeze",
            "/api/governance/canary-unlock",
            "/api/governance/policy-studio",
            "/api/governance/proposals/decide",
            "/api/decisions/rollback-preview",
            "/api/decisions/rollback",
            "/api/streams/stall-remediate",
        ):
            st_ro, _ = _dispatch(ro_server, "POST", route, body_json={})
            assert st_ro == 405, f"Expected 405 on read-only {route}"

            st_csrf, _ = _dispatch(wr_server, "POST", route, body_json={}, headers={"X-SwarmCNS-CSRF": "bad-token"})
            assert st_csrf == 403, f"Expected 403 on bad CSRF {route}"

        # 2. Initial GET /api/governance/state (zero-tax unconfigured)
        st, gov = _dispatch(wr_server, "GET", "/api/governance/state")
        assert st == 200
        assert gov["ok"] is True
        assert gov["configured"] is False
        assert len(gov["templates"]) >= 9
        assert "articles" in (gov["constitution"].get("yaml") or {})
        init_epoch = gov["mandate_epoch"]

        # 3. Activate via 3-choice guided setup
        hdrs = {"X-SwarmCNS-CSRF": wr_server.cns_csrf_token}
        st, setup_res = _dispatch(
            wr_server,
            "POST",
            "/api/governance/setup",
            headers=hdrs,
            body_json={
                "template_id": "solo-builder",
                "safety_mode": "shadow",
                "self_improvement_tier": "L2",
                "daily_cap_usd": 42,
                "expected_mandate_epoch": init_epoch,
            },
        )
        assert st == 200
        assert setup_res["state"]["configured"] is True
        assert setup_res["state"]["effective_governance"]["enforcement_mode"] == "shadow"
        assert setup_res["state"]["effective_governance"]["self_improvement_tier"] == "L2"
        assert setup_res["state"]["effective_governance"]["dials"]["daily_cap_usd"] == 42.0
        new_epoch = setup_res["state"]["mandate_epoch"]
        assert new_epoch > init_epoch

        # Stale mandate_epoch returns 409
        st_stale, _ = _dispatch(
            wr_server,
            "POST",
            "/api/governance/setup",
            headers=hdrs,
            body_json={"template_id": "full-team-engineering", "expected_mandate_epoch": init_epoch},
        )
        assert st_stale == 409

        # 4. Freeze / Unfreeze + Canary Unlock
        st, fr_res = _dispatch(wr_server, "POST", "/api/governance/freeze", headers=hdrs, body_json={"action": "freeze", "reason": "Manual pause"})
        assert st == 200 and fr_res["state"]["freeze"]["frozen"] is True
        st, un_res = _dispatch(wr_server, "POST", "/api/governance/freeze", headers=hdrs, body_json={"action": "unfreeze", "reason": "All clear"})
        assert st == 200 and un_res["state"]["freeze"]["frozen"] is False
        st, cu_res = _dispatch(wr_server, "POST", "/api/governance/canary-unlock", headers=hdrs, body_json={"reason": "Canary verified"})
        assert st == 200 and cu_res["ok"] is True

        # 5. Policy Studio wizard, lint, simulate, propose + proposal decision
        st, wiz = _dispatch(
            wr_server,
            "POST",
            "/api/governance/policy-studio",
            headers=hdrs,
            body_json={"mode": "wizard", "answers": {"team": "solo-builder", "safety_mode": "enforced", "self_improvement_tier": "L2"}},
        )
        assert st == 200 and wiz["source"] == "deterministic_zero_cost" and wiz["lint"]["ok"] is True

        st, sim = _dispatch(wr_server, "POST", "/api/governance/policy-studio", headers=hdrs, body_json={"mode": "simulate"})
        assert st == 200 and "simulation" in sim

        st, prop = _dispatch(
            wr_server,
            "POST",
            "/api/governance/policy-studio",
            headers=hdrs,
            body_json={
                "mode": "propose",
                "title": "Tighten external API gate",
                "rationale": "Require human review for PR comments",
                "is_widening": False,
                "policy": {"schema_version": 1, "enforcement_mode": "shadow", "rules": []},
            },
        )
        assert st == 200 and prop["proposal"]["status"] == "pending"
        prop_id = prop["proposal"]["id"]
        prop_sha = prop["proposal"]["proposal_sha256"]

        # Mismatched sha returns 409
        st_bad_sha, _ = _dispatch(
            wr_server,
            "POST",
            "/api/governance/proposals/decide",
            headers=hdrs,
            body_json={"proposal_id": prop_id, "action": "trial_shadow", "expected_sha256": "deadbeef"},
        )
        assert st_bad_sha == 409

        # Valid trial_shadow then reject_lock
        st, tr_res = _dispatch(
            wr_server,
            "POST",
            "/api/governance/proposals/decide",
            headers=hdrs,
            body_json={"proposal_id": prop_id, "action": "trial_shadow", "expected_sha256": prop_sha},
        )
        assert st == 200 and tr_res["decision"]["proposal"]["status"] == "shadow_trial"

        st_rej, rej_res = _dispatch(
            wr_server,
            "POST",
            "/api/governance/proposals/decide",
            headers=hdrs,
            body_json={"proposal_id": prop_id, "action": "reject_lock", "expected_sha256": prop_sha},
        )
        assert st_rej == 200 and rej_res["decision"]["proposal"]["status"] == "rejected_locked"

        # 6. Flight Recorder timeline
        st, fl = _dispatch(wr_server, "GET", "/api/flight-recorder?limit=25")
        assert st == 200 and fl["count"] >= 3
        assert fl["policy_version_label"].startswith("Policy v")
        assert all("synced" in str(ev.get("policy_version_label") or "") for ev in fl["events"])
    finally:
        ro_server.server_close()
        wr_server.server_close()


def test_decision_rollback_preview_execute_and_stall_remediate(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo)

    # Register decision DEC-100 + record an irreversible external effect
    cns_mandates.register_decision(
        repo,
        decision_id="DEC-100",
        epic="EPIC_001_TST",
        title="Adopt aggressive timeout",
        summary="Set 5s timeout",
        owner_agent="autopilot",
        blocked_cards=["S1-01"],
    )
    cns_remote_transport.record_external_effect(
        repo,
        card_uid="S1-01",
        decision_ids=["DEC-100"],
        kind="github_comment",
        target_ref="github://org/repo/issues/1",
        url_or_msg_id="comment-1",
        reversibility_class="IRREVERSIBLE_EXTERNAL",
    )

    wr_server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": wr_server.cns_csrf_token}
        st, prev = _dispatch(
            wr_server,
            "POST",
            "/api/decisions/rollback-preview",
            headers=hdrs,
            body_json={"decision_id": "DEC-100"},
        )
        assert st == 200
        assert prev["irreversible_external_warning"] is True
        assert prev["preview_sha256"]
        cur_epoch = prev["mandate_epoch"]

        # Wrong mandate epoch -> 409
        st_ep, _ = _dispatch(
            wr_server,
            "POST",
            "/api/decisions/rollback",
            headers=hdrs,
            body_json={
                "decision_id": "DEC-100",
                "preview_sha256": prev["preview_sha256"],
                "expected_mandate_epoch": cur_epoch + 99,
                "reason": "stale",
            },
        )
        assert st_ep == 409

        # Wrong preview sha -> 409
        st_sha, _ = _dispatch(
            wr_server,
            "POST",
            "/api/decisions/rollback",
            headers=hdrs,
            body_json={
                "decision_id": "DEC-100",
                "preview_sha256": "0" * 64,
                "expected_mandate_epoch": cur_epoch,
                "reason": "bad sha",
            },
        )
        assert st_sha == 409

        # Valid 2-step rollback execution
        st_ok, rb_res = _dispatch(
            wr_server,
            "POST",
            "/api/decisions/rollback",
            headers=hdrs,
            body_json={
                "decision_id": "DEC-100",
                "preview_sha256": prev["preview_sha256"],
                "expected_mandate_epoch": cur_epoch,
                "reason": "Owner disagrees with timeout",
                "narrow_rule": True,
            },
        )
        assert st_ok == 200 and rb_res["ok"] is True

        # Stall Remediation: inspect, link_decision, clear_hold, and claimed lock 409
        st_ins, ins_res = _dispatch(
            wr_server,
            "POST",
            "/api/streams/stall-remediate",
            headers=hdrs,
            body_json={"epic_id": "EPIC_001_TST", "card_id": "S1-03", "action": "inspect"},
        )
        assert st_ins == 200 and ins_res["card"]["hold"] is True

        st_lnk, lnk_res = _dispatch(
            wr_server,
            "POST",
            "/api/streams/stall-remediate",
            headers=hdrs,
            body_json={"epic_id": "EPIC_001_TST", "card_id": "S1-03", "action": "link_decision", "decision_id": "DEC-100"},
        )
        assert st_lnk == 200 and lnk_res["decision_id"] == "DEC-100"

        st_clr, clr_res = _dispatch(
            wr_server,
            "POST",
            "/api/streams/stall-remediate",
            headers=hdrs,
            body_json={"epic_id": "EPIC_001_TST", "card_id": "S1-03", "action": "clear_hold"},
        )
        assert st_clr == 200 and clr_res["ok"] is True

        st_clm, _ = _dispatch(
            wr_server,
            "POST",
            "/api/streams/stall-remediate",
            headers=hdrs,
            body_json={"epic_id": "EPIC_001_TST", "card_id": "S1-02", "action": "link_decision", "decision_id": "DEC-100"},
        )
        assert st_clm == 409
    finally:
        wr_server.server_close()


def test_public_export_scrubbing_includes_all_15_v190_forbidden_keys(tmp_path: Path) -> None:
    expected_15 = {
        "source_visibility",
        "sender_email",
        "reply_to",
        "support_ticket_ref",
        "email_message_id",
        "private_policies",
        "policy_proposals",
        "mandate_audit",
        "shadow_audit",
        "flight_recorder",
        "decision_lineage",
        "crm_rules",
        "vip_list",
        "outreach_playbook",
        "crisis_playbook",
    }
    assert expected_15.issubset(cns_site._FORBIDDEN_PUBLIC_KEYS)
    for key in expected_15:
        violations = cns_site.check_public_secret_hygiene({key: "sensitive"})
        assert violations, f"Expected hygiene violation for forbidden key {key!r}"

    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo, "EPIC_001_PUB")
    _create_epic_with_cards(repo, "EPIC_002_PRV", rel_parent="private-epics", private_epic_md=True)
    out_dir = tmp_path / "public-out"
    res = cns_site.export_public_progress(repo, out_dir, epic_mod=epic_mod)
    exported = json.loads((out_dir / "public-status.json").read_text(encoding="utf-8"))
    assert Path(res["status_path"]).is_file()
    assert not cns_site.check_public_secret_hygiene(exported, repo_root=repo)
    assert all(e["id"] != "EPIC_002_PRV" for e in exported["epics"])


# ---------------------------------------------------------------------------
# 3. IDE-21 Hybrid Dashboard Chat (Tiers 1, 2, 3, and 4)
# ---------------------------------------------------------------------------


def test_ide21_tier1_slash_fast_path_and_toggle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo)
    snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)

    # Configure external LLM provider to prove Tier 1 bypasses LLM calls when enabled!
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy-value")
    cns_chat_store.save_settings(
        repo,
        {"provider": "openai", "model": "gpt-4o-mini", "api_key_env": "OPENAI_API_KEY", "local_slash_fast_path": True},
        scope="repo",
    )

    llm_calls: list[str] = []

    def _fail_if_called(*args: Any, **kwargs: Any):
        llm_calls.append(kwargs.get("message") or (args[2] if len(args) > 2 else ""))
        return {"provider": "openai:gpt-4o-mini", "reply": "LLM CALLED", "proposals": [], "writable": True}, ""

    monkeypatch.setattr(cns_control, "_dispatch_llm_chat", _fail_if_called)

    # Read commands execute $0 fast-path without invoking LLM
    for cmd in ("/help", "/ready", "/blocked", "/board", "/status", "/claimed"):
        res = cns_control.handle_chat_message(repo, snap, cmd, writable=True, persist=False)
        assert res.get("fast_path") is True
        assert res["provider"] == "local"
        assert res["proposals"] == []
    assert llm_calls == []

    # Approve-gated proposal commands produce proposals (never auto-executed)
    res_pause = cns_control.handle_chat_message(repo, snap, "/pause Holding for review", writable=True, persist=False)
    assert res_pause["proposals"][0]["action"] == "pause_board"

    res_resume = cns_control.handle_chat_message(repo, snap, "/resume All clear", writable=True, persist=False)
    assert res_resume["proposals"][0]["action"] == "resume_board"

    res_hold = cns_control.handle_chat_message(repo, snap, "/hold S1-01 waiting on spec", writable=True, persist=False)
    assert res_hold["proposals"][0]["action"] == "set_hold"
    assert res_hold["proposals"][0]["payload"]["hold"] is True

    res_unhold = cns_control.handle_chat_message(repo, snap, "/unhold S1-03", writable=True, persist=False)
    assert res_unhold["proposals"][0]["action"] == "set_hold"
    assert res_unhold["proposals"][0]["payload"]["hold"] is False

    res_prio = cns_control.handle_chat_message(repo, snap, "/prio S1-01 1", writable=True, persist=False)
    assert res_prio["proposals"][0]["action"] == "set_priority"
    assert res_prio["proposals"][0]["payload"]["priority"] == 1

    res_fo = cns_control.handle_chat_message(repo, snap, "/follow-on S1-02: Add mobile QA", writable=True, persist=False)
    assert res_fo["proposals"][0]["action"] == "add_follow_on"

    res_idea = cns_control.handle_chat_message(repo, snap, "/idea Try SQLite WAL checkpoints", writable=True, persist=False)
    assert res_idea["proposals"][0]["action"] == "quick_capture_card"

    res_inb = cns_control.handle_chat_message(repo, snap, "/inbox EPIC_001_TST: Freeze feature branch", writable=True, persist=False)
    assert res_inb["proposals"][0]["action"] == "queue_inbox"

    res_ans = cns_control.handle_chat_message(repo, snap, "/answer S1-03: Approved", writable=True, persist=False)
    assert res_ans["proposals"][0]["action"] == "answer_awaiting"

    # Claimed card locks preserved in /slash fast-path!
    res_locked_prio = cns_control.handle_chat_message(repo, snap, "/prio S1-02 1", writable=True, persist=False)
    assert res_locked_prio["proposals"] == []
    assert "claimed" in res_locked_prio["reply"].lower()

    res_locked_hold = cns_control.handle_chat_message(repo, snap, "/hold S1-02 stop now", writable=True, persist=False)
    assert res_locked_hold["proposals"][0]["action"] == "queue_inbox"
    assert llm_calls == []

    # Toggle OFF: local_slash_fast_path=False routes /ready to LLM
    cns_chat_store.save_settings(
        repo,
        {"provider": "openai", "model": "gpt-4o-mini", "api_key_env": "OPENAI_API_KEY", "local_slash_fast_path": False},
        scope="repo",
    )
    res_off = cns_control.handle_chat_message(repo, snap, "/ready", writable=True, persist=False)
    assert res_off["reply"] == "LLM CALLED"
    assert len(llm_calls) == 1


def test_ide21_tier2_pre_extractor_and_tier3_regex_crucible(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo)
    snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)

    # Tier 2: Pre-extractor & advisory prompt framing
    assert "advisory" in cns_control._SYSTEM_PROMPT.lower()
    pre = cns_control._pre_extract_chat_context(snap, "Is S1-02 on hold?")
    assert pre["mentioned_card"]["id"] == "S1-02"
    assert pre["locked_by_claim"] is True
    assert pre["candidate_intent"]["action"] == "read_only_question"

    bundle = cns_control._build_relevant_context(snap, "Is S1-02 on hold?", pre_extracted=pre)
    assert bundle["pre_extracted"]["locked_by_claim"] is True
    assert bundle["pre_extracted"]["candidate_intent"]["confidence"] == "advisory"

    # Tier 3: Interrogative & negation guards (NEVER propose mutations!)
    for safe_question in (
        "Is S1-02 on hold?",
        "Is S1-03 on hold?",
        "What is the priority of S1-02?",
        "Should we pause all swarms?",
        "Don't pause all swarms",
        "Do not hold S1-01",
    ):
        res = cns_control.handle_chat_message(repo, snap, safe_question, writable=True, persist=False)
        assert res["proposals"] == [], f"Unexpected mutation proposal for {safe_question!r}: {res['proposals']}"

    # Card mention precedence over broad recall topic blurb
    res_recall_card = cns_control.handle_chat_message(repo, snap, "Did we mention recall on S1-03?", writable=False, persist=False)
    assert "S1-03" in res_recall_card["reply"]
    assert "S1-03 Title" in res_recall_card["reply"] or "Investigate recall cache indexing" in res_recall_card["reply"]

    # Polite leading prefixes accepted on mutations
    res_polite_idea = cns_control.handle_chat_message(repo, snap, "Please add idea: Batch telemetry snapshots", writable=True, persist=False)
    assert res_polite_idea["proposals"][0]["action"] == "quick_capture_card"

    res_polite_fo = cns_control.handle_chat_message(repo, snap, "Go ahead and add follow-on after S1-02: Verify schema", writable=True, persist=False)
    assert res_polite_fo["proposals"][0]["action"] == "add_follow_on"

    # Honest fall-through points to /help and Settings LLM options
    res_unknown = cns_control.handle_chat_message(repo, snap, "Zebra quantum banana smoothie", writable=False, persist=False)
    assert "/help" in res_unknown["reply"]
    assert "Settings" in res_unknown["reply"]
    assert "Built-In Commands Only ($0, No AI)" in res_unknown["reply"]

    # v1.9.0 "what's new" preserves v1.8.0 and includes v1.9.0
    res_wn = cns_control.handle_chat_message(repo, snap, "What's new in EOS?", writable=False, persist=False)
    assert "v1.9.0" in res_wn["reply"]
    assert "Policy Studio" in res_wn["reply"]
    assert "v1.8.0" in res_wn["reply"]


def test_ide21_tier4_honest_settings_copy_and_api_roundtrip(tmp_path: Path) -> None:
    assert cns_chat_store.PROVIDER_CATALOG[0]["label"] == "Built-In Commands Only ($0, No AI)"
    assert cns_chat_store.DEFAULT_SETTINGS["local_slash_fast_path"] is True

    repo = _init_git_repo(tmp_path)
    _create_epic_with_cards(repo)
    wr_server = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        hdrs = {"X-SwarmCNS-CSRF": wr_server.cns_csrf_token}
        st, ch_state = _dispatch(wr_server, "GET", "/api/chat/state")
        assert st == 200 and ch_state["settings"]["local_slash_fast_path"] is True

        st, saved = _dispatch(
            wr_server,
            "POST",
            "/api/settings",
            headers=hdrs,
            body_json={"provider": "local", "model": "eos-local", "local_slash_fast_path": False, "scope": "repo"},
        )
        assert st == 200 and saved["settings"]["local_slash_fast_path"] is False

        st2, ch_state2 = _dispatch(wr_server, "GET", "/api/chat/state")
        assert st2 == 200 and ch_state2["settings"]["local_slash_fast_path"] is False
    finally:
        wr_server.server_close()
