"""Tests for EOS v1.10.0 S1-13:
- Autopilot persona routing, fail-closed unknown personas, read-only diff enforcement,
  and strict_v2 zero-diff audit support (no code PRs)
- resolve_headless_worker_model_route() + CNS_PERSONA*/CNS_MODEL_* env + writer_model_family
  propagation + StartupContextMiddleware bounded persona guidance
- Opt-in loop-safe consult_before_reject (--kind consult) in Autopilot, cns_board.py,
  cns_reflex.py, and cns_board_poll.py
- Optional deterministic $0 Gherkin AC validator & monotonic require_gherkin_ac in
  cns_plan_gate.py preserving 256-state Lean 4 #63
"""

from __future__ import annotations

import ast
import inspect
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
HOOKS_DIR = REPO_ROOT / "plugins" / "antigravity-swarmcns" / "hooks"
for _p in (REPO_ROOT, FRAMEWORK_DIR, HOOKS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_autopilot_kernel  # noqa: E402
import cns_board  # noqa: E402
import cns_board_poll  # noqa: E402
import cns_config  # noqa: E402
import cns_llm_router  # noqa: E402
import cns_plan_gate as epg  # noqa: E402
import cns_reflex  # noqa: E402
import epic as epic_mod  # noqa: E402
from modules.autopilot import autopilot, runners  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    epic_mod.clear_path_caches()
    epic_mod.clear_repo_config_cache()
    return fake_home


def _init_repo(
    tmp_path: Path,
    name: str = "s13_repo",
    *,
    extra_cfg: dict[str, Any] | None = None,
    autopilot_cfg: dict[str, Any] | None = None,
    autopilot_v2_cfg: dict[str, Any] | None = None,
    personas_cfg: dict[str, Any] | None = None,
    owns_paths: list[str] | None = None,
    persona: str | None = None,
    acceptance: str = "Pass checks.",
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")

    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("def run() -> int:\n    return 1\n", encoding="utf-8")
    (repo / "docs").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "GUIDE.md").write_text("# Guide\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-site/\n", encoding="utf-8")

    cns_dir = repo / "eos"
    (cns_dir / "footers").mkdir(parents=True, exist_ok=True)
    (cns_dir / "footers" / "portable.md").write_text("Portable footer.\n", encoding="utf-8")

    rc_data: dict[str, Any] = {
        "repo_id": f"{name}-id",
        "brief": {"footer_template": "portable"},
        "modules": ["autopilot"],
        "autopilot": {"enabled": True, "max_workers": 2, **(autopilot_cfg or {})},
        "autopilot_v2": {
            "enabled": True,
            "max_workers": 2,
            "self_heal_enabled": False,
            "auto_pr_enabled": False,
            **(autopilot_v2_cfg or {}),
        },
        "worktree": {"enabled": True, "isolation_mode": "sibling"},
    }
    if personas_cfg is not None:
        rc_data["personas"] = personas_cfg
    if extra_cfg:
        rc_data.update(extra_cfg)
    (cns_dir / "cns_repo_config.yaml").write_text(yaml.safe_dump(rc_data, sort_keys=False), encoding="utf-8")

    epic_dir = repo / "specs" / "EPIC_001_S13"
    epic_mod.init_epic(epic_dir, "EPIC_001_S13", "S1-13 Test Epic", light=False, scope="Test scope.")
    ep = epic_mod.load_epic(epic_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Test Card",
        "S1",
        lane="core",
        owns_paths=owns_paths if owns_paths is not None else [],
        scope="Execute test task.",
        acceptance=acceptance,
    )
    if persona is not None:
        card_p = ep.work / "S1-01.md"
        txt = card_p.read_text(encoding="utf-8")
        card_p.write_text(txt.replace("lane: core\n", f"lane: core\npersona: {persona}\n", 1), encoding="utf-8")

    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init baseline")
    return repo, epic_dir


def _write_custom_local_runner(repo: Path, python_script: str) -> None:
    local_dir = repo / ".eos-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    rpath = local_dir / "autopilot_runners.json"
    payload = {
        "runners": {
            "custom-local": {
                "command": [sys.executable, "-c", python_script],
                "prompt_mode": "stdin",
                "timeout_seconds": 30.0,
            }
        }
    }
    rpath.write_text(json.dumps(payload), encoding="utf-8")
    os.chmod(rpath, 0o600)


# ---------------------------------------------------------------------------
# 1. Autopilot Persona Routing, Read-Only Diff Enforcement & Zero-Diff Audit
# ---------------------------------------------------------------------------


def test_autopilot_unknown_or_disabled_persona_fails_closed(tmp_path: Path) -> None:
    repo, epic_dir = _init_repo(
        tmp_path,
        "unknown_persona",
        personas_cfg={
            "auditor": {"role": "auditor", "can_edit_code": False, "enabled": False},
        },
        persona="nonexistent_role",
    )
    res_missing = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="dry-run",
        dry_run=True,
        master_policy={},
    )
    assert res_missing["ok"] is False
    assert res_missing["gate_allowed"] is False
    assert res_missing["gate_reason"] == "deny_unknown_persona"

    # Explicit enabled: false persona also fails closed
    ep = epic_mod.load_epic(epic_dir)
    card_p = ep.work / "S1-01.md"
    card_p.write_text(
        card_p.read_text(encoding="utf-8").replace("persona: nonexistent_role", "persona: auditor"),
        encoding="utf-8",
    )
    res_disabled = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="dry-run",
        master_policy={},
    )
    assert res_disabled["ok"] is False
    assert res_disabled["gate_allowed"] is False
    assert res_disabled["gate_reason"] == "deny_unknown_persona"


def test_check_diff_in_scope_readonly_persona_even_with_empty_owns_paths() -> None:
    cfg: dict[str, Any] = {}
    # Read-only persona editing code fails even when owns_paths is empty!
    ok_code, reason_code = autopilot._check_diff_in_scope(
        ["src/app.py"],
        [],
        repo_config=cfg,
        can_edit_code=False,
    )
    assert ok_code is False
    assert reason_code == "readonly_persona_edited_code:src/app.py"

    # Read-only persona editing doc outside allowed_write_paths fails closed!
    ok_out, reason_out = autopilot._check_diff_in_scope(
        ["specs/NOTE.md"],
        [],
        repo_config=cfg,
        can_edit_code=False,
        allowed_write_paths=["docs/**"],
    )
    assert ok_out is False
    assert reason_out == "readonly_persona_out_of_write_scope:specs/NOTE.md"

    # Read-only persona editing doc inside allowed_write_paths succeeds
    ok_doc, reason_doc = autopilot._check_diff_in_scope(
        ["docs/GUIDE.md"],
        [],
        repo_config=cfg,
        can_edit_code=False,
        allowed_write_paths=["docs/**"],
    )
    assert ok_doc is True
    assert reason_doc == ""


def test_autopilot_readonly_persona_diff_rejection_and_zero_diff_audit_pass(tmp_path: Path) -> None:
    # 1. Read-only persona writing code when owns_paths is empty MUST be rejected & rewound
    repo, epic_dir = _init_repo(
        tmp_path,
        "ro_diff_reject",
        personas_cfg={
            "security_auditor": {
                "role": "auditor",
                "can_edit_code": False,
                "allowed_write_paths": [],
                "guidance": "Inspect security posture only. Do not modify source files.",
            }
        },
        persona="security_auditor",
        owns_paths=[],
    )
    _write_custom_local_runner(
        repo,
        "from pathlib import Path; Path('src/sneaky.py').write_text('x = 1\\n', encoding='utf-8')",
    )
    res_bad = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        cross_model_verifier=lambda _ctx: {"passed": True, "auditor_model_family": "google_gemini"},
        master_policy={},
    )
    assert res_bad["ok"] is False
    assert res_bad["profile"]["name"] == "engineer"
    assert "edit_owned_paths" not in res_bad["profile"]["allow"]
    assert "edit_owned_paths" in res_bad["profile"]["deny"]
    item_bad = res_bad["dispatched"][0]
    assert item_bad["ok"] is False
    assert item_bad["phase"] == "REWOUND_TODO"
    assert item_bad["reason"] == "readonly_persona_out_of_write_scope:src/sneaky.py" or item_bad["reason"].startswith(
        "readonly_persona_"
    )
    # Also verify worker agent was bound as f"{slug}-{slot}"
    ep_after_bad = epic_mod.load_epic(epic_dir)
    assert "security_auditor-1" in ep_after_bad.work.joinpath("S1-01.md").read_text(encoding="utf-8")

    # 2. Read-only zero-diff audit PASSES under strict_v2 and skips PR creation
    repo2, epic_dir2 = _init_repo(
        tmp_path,
        "ro_zero_diff_ok",
        autopilot_v2_cfg={"auto_pr_enabled": True},
        personas_cfg={
            "security_auditor": {
                "role": "auditor",
                "can_edit_code": False,
                "allowed_write_paths": [],
                "guidance": "Audit code without writing patches.",
            }
        },
        persona="security_auditor",
        owns_paths=[],
    )
    _write_custom_local_runner(repo2, "print('audit complete: 0 findings')")
    pr_calls: list[Any] = []
    res_ok = autopilot.dispatch_epic(
        repo2,
        epic_path=epic_dir2,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        auto_pr_enabled=True,
        auto_pr_owner_repo="swarmcns/swarmcns",
        auto_pr_transport_fn=lambda *a, **kw: pr_calls.append((a, kw)) or {"ok": True},
        verify_cmd=[sys.executable, "-c", "print('2 passed')"],
        cross_model_verifier=lambda _ctx: {"passed": True, "auditor_model_family": "google_gemini"},
        master_policy={},
    )
    assert res_ok["ok"] is True
    item_ok = res_ok["dispatched"][0]
    assert item_ok["phase"] == "DONE"
    assert item_ok["pr"] is None
    assert pr_calls == []
    assert item_ok["persona"] == "security_auditor"

    # 3. Normal coder with zero-diff under strict_v2 MUST STILL fail closed with empty_diff
    repo3, epic_dir3 = _init_repo(
        tmp_path,
        "coder_zero_diff_fail",
        personas_cfg={"coder": {"role": "coder", "can_edit_code": True}},
        persona="coder",
        owns_paths=["src/app.py"],
    )
    _write_custom_local_runner(repo3, "print('did nothing')")
    res_coder = autopilot.dispatch_epic(
        repo3,
        epic_path=epic_dir3,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        cross_model_verifier=lambda _ctx: {"passed": True, "auditor_model_family": "google_gemini"},
        master_policy={},
    )
    assert res_coder["ok"] is False
    assert res_coder["dispatched"][0]["reason"] == "empty_diff"


# ---------------------------------------------------------------------------
# 2. Model Router Wiring, CNS_MODEL_* Env, writer_model_family & Context
# ---------------------------------------------------------------------------


def test_model_route_persona_surface_untrusted_denial_env_and_same_family(tmp_path: Path) -> None:
    repo, epic_dir = _init_repo(
        tmp_path,
        "model_route_repo",
        personas_cfg={
            "security_auditor": {
                "role": "auditor",
                "can_edit_code": False,
                "model_profile": "claude_auditor",
                "guidance": "Check auth boundaries and secret leaks carefully.",
            },
            "coder": {
                "role": "coder",
                "can_edit_code": True,
                "model_profile": "claude_writer",
            },
        },
        persona="coder",
        owns_paths=["src/app.py"],
    )
    cns_llm_router.save_models_config(
        repo,
        {
            "profiles": {
                "claude_writer": {
                    "provider": "anthropic",
                    "model": "claude-sonnet-4-20250514",
                    "api_key_env": "ANTHROPIC_API_KEY",
                    "allow_card_override": True,
                },
                "claude_auditor": {
                    "provider": "anthropic",
                    "model": "claude-opus-4-5",
                    "api_key_env": "ANTHROPIC_API_KEY",
                    "allow_card_override": False,
                },
                "gemini_worker": {
                    "provider": "gemini",
                    "model": "gemini-2.5-flash",
                    "api_key_env": "GEMINI_API_KEY",
                    "allow_card_override": True,
                },
            },
            "surfaces": {
                "headless_worker": {"profile": "gemini_worker", "fallbacks": []},
                "cross_model_verifier": {"profile": "claude_auditor", "fallbacks": []},
            },
        },
    )

    # 1. Surface selection: auditor/verifier/critic -> cross_model_verifier; else headless_worker
    r_aud = cns_autopilot_kernel.resolve_headless_worker_model_route(
        repo,
        persona={"slug": "security_auditor", "role": "auditor", "model_profile": "claude_auditor"},
    )
    assert r_aud["ok"] is True
    assert r_aud["surface"] == "cross_model_verifier"
    assert r_aud["selected_profile"] == "claude_auditor"
    assert r_aud["model_family"] == "anthropic_claude"

    r_cod = cns_autopilot_kernel.resolve_headless_worker_model_route(
        repo,
        persona={"slug": "coder", "role": "coder", "model_profile": "claude_writer"},
    )
    assert r_cod["ok"] is True
    assert r_cod["surface"] == "headless_worker"
    assert r_cod["selected_profile"] == "claude_writer"
    assert r_cod["model_family"] == "anthropic_claude"

    # 2. Untrusted/quarantined card trying to override model_profile fails closed
    r_untrusted = cns_autopilot_kernel.resolve_headless_worker_model_route(
        repo,
        card_meta={"id": "INB-1", "model_profile": "gemini_worker"},
        is_quarantined=True,
    )
    assert r_untrusted["ok"] is False
    assert r_untrusted["gate_decision"] == "deny_untrusted_card_override"

    # Trusted card requesting frontier/allow_card_override=False profile also fails closed in dispatch_epic
    ep = epic_mod.load_epic(epic_dir)
    card_p = ep.work / "S1-01.md"
    card_p.write_text(
        card_p.read_text(encoding="utf-8").replace("lane: core\n", "lane: core\nmodel_profile: claude_auditor\n", 1),
        encoding="utf-8",
    )
    res_denied_ov = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="dry-run",
        dry_run=True,
        master_policy={},
    )
    assert res_denied_ov["ok"] is False
    assert res_denied_ov["gate_reason"] == "deny_untrusted_card_override"

    # Remove card override so trusted persona model_profile applies
    card_p.write_text(
        card_p.read_text(encoding="utf-8").replace("model_profile: claude_auditor\n", "", 1),
        encoding="utf-8",
    )

    # 3. Runner receives CNS_PERSONA* and CNS_MODEL_* env vars with ZERO secret leaks,
    #    AND resolved writer_model_family propagates to _invoke_cross_model_verifier!
    env_dump_file = repo / ".eos-local" / "captured_env.json"
    _write_custom_local_runner(
        repo,
        (
            "import json, os; from pathlib import Path; "
            f"Path({str(env_dump_file)!r}).write_text(json.dumps(dict(os.environ)), encoding='utf-8'); "
            "Path('src/app.py').write_text('def run() -> int:\\n    return 2\\n', encoding='utf-8')"
        ),
    )
    seen_writer_families: list[str] = []

    def _same_family_verifier(ctx: dict[str, Any]) -> dict[str, Any]:
        seen_writer_families.append(str(ctx.get("writer_model_family") or ""))
        return {"passed": True, "auditor_model_family": "anthropic_claude"}

    res_same_fam = autopilot.dispatch_epic(
        repo,
        epic_path=epic_dir,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        base_env={
            **os.environ,
            "OPENAI_API_KEY": "sk-secret-openai",
            "ANTHROPIC_API_KEY": "sk-ant-secret",
            "GITHUB_TOKEN": "ghp_secret1234567890123456",
            "MY_CUSTOM_SECRET": "topsecret",
        },
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        cross_model_verifier=_same_family_verifier,
        master_policy={},
    )
    assert res_same_fam["ok"] is False
    assert res_same_fam["dispatched"][0]["phase"] == "HELD"
    assert res_same_fam["dispatched"][0]["reason"] == "same_model_self_audit_denied"
    assert seen_writer_families == ["anthropic_claude"]

    captured_env = json.loads(env_dump_file.read_text(encoding="utf-8"))
    assert captured_env["CNS_PERSONA"] == "coder"
    assert captured_env["CNS_PERSONA_CAN_EDIT_CODE"] == "true"
    assert captured_env["CNS_MODEL_PROFILE"] == "claude_writer"
    assert captured_env["CNS_MODEL_PROVIDER"] == "anthropic"
    assert captured_env["CNS_MODEL_ID"] == "claude-sonnet-4-20250514"
    assert captured_env["CNS_MODEL_FAMILY"] == "anthropic_claude"
    for k in captured_env:
        assert not k.endswith(("_API_KEY", "_TOKEN", "_SECRET")) or k == "CNS_RUN_TOKEN"


def test_startup_context_injects_bounded_persona_guidance(tmp_path: Path) -> None:
    long_guidance = "Verify invariants carefully. " * 60  # > 1500 chars
    repo, _ = _init_repo(
        tmp_path,
        "ctx_guidance",
        personas_cfg={
            "security_auditor": {
                "role": "auditor",
                "can_edit_code": False,
                "guidance": long_guidance + " sk-secretkey1234567890",
            }
        },
    )
    mw = cns_autopilot_kernel.StartupContextMiddleware(repo)
    pkt = mw.build_context(
        active_card={
            "id": "S1-01",
            "uid": "EPIC_001_S13/S1-01",
            "title": "Audit task",
            "status": "in_progress",
            "persona": "security_auditor",
            "scope": "S" * 1500,
            "acceptance": "A" * 1500,
        },
        active_epic={"id": "EPIC_001_S13", "title": "S1-13"},
    )
    sc = pkt["short_term"]["card"]
    assert sc["persona"] == "security_auditor"
    assert sc["persona_can_edit_code"] is False
    assert len(sc["persona_guidance"]) <= 600
    assert "sk-secretkey1234567890" not in sc["persona_guidance"]
    assert len(json.dumps(pkt["short_term"], ensure_ascii=False, sort_keys=True)) <= 4000
    assert "- Persona: security_auditor" in pkt["rendered_prompt"]
    assert "- Persona Guidance:" in pkt["rendered_prompt"]


# ---------------------------------------------------------------------------
# 3. Bounded Async consult_before_reject & Loop-Safe --kind consult
# ---------------------------------------------------------------------------


def test_autopilot_consult_before_reject_async_and_halt_poll(tmp_path: Path) -> None:
    # 1. Opt-out default (consult_before_reject=False) -> 0 consult messages posted
    repo_off, ep_off = _init_repo(tmp_path, "consult_off", owns_paths=["src/app.py"])
    _write_custom_local_runner(
        repo_off,
        "from pathlib import Path; Path('src/app.py').write_text('def run() -> int:\\n    return 2\\n', encoding='utf-8')",
    )
    res_off = autopilot.dispatch_epic(
        repo_off,
        epic_path=ep_off,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        cross_model_verifier=lambda _c: {"passed": False, "reason": "needs_review"},
        master_policy={},
    )
    assert res_off["dispatched"][0]["phase"] == "HELD"
    assert res_off["dispatched"][0]["consult"] is None
    assert cns_board.read_messages(repo_off, kind="consult", limit=20) == []

    # 2. Opt-in async default (consult_before_reject=True, consult_wait_seconds=0)
    repo_async, ep_async = _init_repo(
        tmp_path,
        "consult_async",
        autopilot_cfg={"consult_before_reject": True, "consult_wait_seconds": 0, "max_consult_rounds": 1},
        owns_paths=["src/app.py"],
    )
    _write_custom_local_runner(
        repo_async,
        "from pathlib import Path; Path('src/app.py').write_text('def run() -> int:\\n    return 2\\n', encoding='utf-8')",
    )
    res_async = autopilot.dispatch_epic(
        repo_async,
        epic_path=ep_async,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        cross_model_verifier=lambda _c: {
            "passed": False,
            "reason": "missing_edge_case",
            "feedback": "Check token=sk-supersecretvalue123456 handling",
        },
        master_policy={},
    )
    item_async = res_async["dispatched"][0]
    assert item_async["phase"] == "HELD"
    assert item_async["consult"]["posted"] is True
    assert item_async["consult"]["wait_seconds"] == 0.0
    assert item_async["consult"]["thread_id"].startswith("consult:EPIC_001_S13:S1-01:e")
    consult_msgs = cns_board.read_messages(repo_async, kind="consult", limit=20, fence=False)
    assert len(consult_msgs) == 1
    assert consult_msgs[0]["priority"] == "normal"
    assert consult_msgs[0]["thread_id"] == item_async["consult"]["thread_id"]
    assert len(consult_msgs[0]["message"]) <= 1200
    assert "sk-supersecretvalue123456" not in consult_msgs[0]["message"]

    # 3. Halt-poll-aware wait when consult_wait_seconds > 0
    repo_halt, ep_halt = _init_repo(
        tmp_path,
        "consult_halt",
        autopilot_cfg={"consult_before_reject": True, "consult_wait_seconds": 10.0, "max_consult_rounds": 1},
        owns_paths=["src/app.py"],
    )
    _write_custom_local_runner(
        repo_halt,
        "from pathlib import Path; Path('src/app.py').write_text('def run() -> int:\\n    return 2\\n', encoding='utf-8')",
    )
    poll_state = {"ticks": 0}

    def _halt_on_second_tick() -> str:
        poll_state["ticks"] += 1
        return "external_stop" if poll_state["ticks"] >= 2 else ""

    t0 = time.monotonic()
    res_halt = autopilot.dispatch_epic(
        repo_halt,
        epic_path=ep_halt,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        poll_halt_fn=_halt_on_second_tick,
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        cross_model_verifier=lambda _c: {"passed": False, "reason": "ambiguous_spec"},
        master_policy={},
    )
    elapsed = time.monotonic() - t0
    # Must exit well before the 10.0s consult wait window (allowing CI runner subprocess overhead)
    assert elapsed < 7.0
    assert res_halt["dispatched"][0]["phase"] == "HELD"
    assert res_halt["dispatched"][0]["consult"]["halted_reason"] == "external_stop"

    # 4. Bounded reply during consult_wait_seconds > 0 feeds guidance into retry & passes
    repo_reply, ep_reply = _init_repo(
        tmp_path,
        "consult_reply",
        autopilot_cfg={"consult_before_reject": True, "consult_wait_seconds": 6.0, "max_consult_rounds": 1},
        owns_paths=["src/app.py"],
    )
    _write_custom_local_runner(
        repo_reply,
        "from pathlib import Path; Path('src/app.py').write_text('def run() -> int:\\n    return 2\\n', encoding='utf-8')",
    )
    ver_calls = {"n": 0}

    def _reply_thread_worker() -> None:
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            cmsgs = cns_board.read_messages(repo_reply, kind="consult", limit=10, fence=False)
            if cmsgs:
                cns_board.post_message(
                    repo_reply,
                    from_agent="coordinator",
                    to=f"@{cmsgs[0]['from_agent']}",
                    kind="consult",
                    thread_id=cmsgs[0]["thread_id"],
                    epic="EPIC_001_S13",
                    card="S1-01",
                    message="Use fallback=true and retry.",
                    update_presence=False,
                )
                return
            time.sleep(0.02)

    def _verifier_pass_on_round2(ctx: dict[str, Any]) -> dict[str, Any]:
        ver_calls["n"] += 1
        if ver_calls["n"] == 1:
            return {"passed": False, "reason": "needs_consult"}
        return {"passed": True, "auditor_model_family": "google_gemini"}

    replier = threading.Thread(target=_reply_thread_worker, daemon=True)
    replier.start()
    res_rep = autopilot.dispatch_epic(
        repo_reply,
        epic_path=ep_reply,
        profile_name="engineer",
        runner_name="custom-local",
        card_id="S1-01",
        strict_v2=True,
        verify_cmd=[sys.executable, "-c", "print('1 passed')"],
        cross_model_verifier=_verifier_pass_on_round2,
        master_policy={},
    )
    replier.join(timeout=5.0)
    assert res_rep["ok"] is True
    assert res_rep["dispatched"][0]["phase"] == "DONE"
    assert res_rep["dispatched"][0]["consult"]["reply_received"] is True


def test_board_reflex_and_poll_hook_consult_safety(tmp_path: Path) -> None:
    repo, _ = _init_repo(tmp_path, "board_consult")
    assert "consult" in cns_board.VALID_MESSAGE_KINDS
    assert "consult" not in cns_board.PAUSE_ALLOWED_MESSAGE_KINDS

    # 1. Force priority="normal" even if caller passes "high"/"critical"
    m1 = cns_board.post_message(
        repo,
        from_agent="worker-1",
        to="@coordinator",
        kind="consult",
        priority="critical",
        thread_id="consult:EPIC_001_S13:S1-01:e1",
        epic="EPIC_001_S13",
        card="S1-01",
        message="Consult round 1 question",
        master_policy={},
    )
    assert m1["priority"] == "normal"

    # 2. Hard mechanical cap: 4 consult messages (2 round-trips) allowed, 5th raises BoardPolicyError
    for idx in range(2, 5):
        cns_board.post_message(
            repo,
            from_agent="coordinator" if idx % 2 == 0 else "worker-1",
            to="@worker-1" if idx % 2 == 0 else "@coordinator",
            kind="consult",
            thread_id="consult:EPIC_001_S13:S1-01:e1",
            epic="EPIC_001_S13",
            card="S1-01",
            message=f"Consult msg {idx}",
            master_policy={},
        )
    # 5th on same thread_id fails
    with pytest.raises(cns_board.BoardPolicyError):
        cns_board.post_message(
            repo,
            from_agent="worker-1",
            to="@coordinator",
            kind="consult",
            thread_id="consult:EPIC_001_S13:S1-01:e1",
            epic="EPIC_001_S13",
            card="S1-01",
            message="Consult msg 5 overflow",
            master_policy={},
        )
    # Even a NEW thread_id on the SAME (epic, card) fails once per-(epic, card) cap is hit!
    with pytest.raises(cns_board.BoardPolicyError):
        cns_board.post_message(
            repo,
            from_agent="worker-1",
            to="@coordinator",
            kind="consult",
            thread_id="consult:EPIC_001_S13:S1-01:e1-newthread",
            epic="EPIC_001_S13",
            card="S1-01",
            message="Bypass attempt via new thread_id",
            master_policy={},
        )

    # 3. master_policy downward clamp (max_consult_rounds: 1 -> max 2 messages)
    cns_board.post_message(
        repo,
        from_agent="worker-2",
        to="@coordinator",
        kind="consult",
        thread_id="consult:EPIC_001_S13:S1-02:e1",
        epic="EPIC_001_S13",
        card="S1-02",
        message="Clamp test 1",
        master_policy={"max_consult_rounds": 1},
    )
    cns_board.post_message(
        repo,
        from_agent="coordinator",
        to="@worker-2",
        kind="consult",
        thread_id="consult:EPIC_001_S13:S1-02:e1",
        epic="EPIC_001_S13",
        card="S1-02",
        message="Clamp test 2",
        master_policy={"max_consult_rounds": 1},
    )
    with pytest.raises(cns_board.BoardPolicyError):
        cns_board.post_message(
            repo,
            from_agent="worker-2",
            to="@coordinator",
            kind="consult",
            thread_id="consult:EPIC_001_S13:S1-02:e1",
            epic="EPIC_001_S13",
            card="S1-02",
            message="Clamp test 3 blocked",
            master_policy={"max_consult_rounds": 1},
        )

    # 4. Excluded from unread_coordinator_directives() AND cns_board_poll._collect_unread_directives()
    #    even if a legacy/hand-crafted consult message had priority=high
    bdir = cns_board.board_dir(repo)
    msg_file = bdir / "messages.jsonl"
    crafted = {
        "id": "MSG-20261211-999999-aaaaaa",
        "ts": "2026-12-11T12:00:00Z",
        "from_agent": "worker-9",
        "to": "@coordinator",
        "kind": "consult",
        "priority": "high",
        "thread_id": "consult:crafted",
        "message": "Crafted high-priority consult",
    }
    msg_file.write_text(msg_file.read_text(encoding="utf-8") + json.dumps(crafted) + "\n", encoding="utf-8")
    assert cns_board.unread_coordinator_directives(repo, epic_id="EPIC_001_S13") == []
    assert cns_board_poll._collect_unread_directives(bdir) == []

    # 5. cns_reflex classifies kind="consult" as non-waking board_noise (no ping-pong loop!)
    ep_rx = epic_mod.load_epic(repo / "specs" / "EPIC_001_S13")
    epic_mod.claim_card(ep_rx, "S1-01", agent="worker-1")
    rx_res = cns_reflex.evaluate_reflexes(repo, epic_dir=repo / "specs" / "EPIC_001_S13", dry_run=True)
    assert rx_res["wake_recommendations"] == []
    assert all(ev.get("event_type") != "board_addressed_message" for ev in rx_res.get("events", []))

    # 6. Pause gate denies kind="consult" (not in PAUSE_ALLOWED_MESSAGE_KINDS)
    cns_board.pause_board(repo, message="Emergency hold", by="owner")
    with pytest.raises(cns_board.BoardPausedError):
        cns_board.post_message(
            repo,
            from_agent="worker-3",
            to="@coordinator",
            kind="consult",
            epic="EPIC_001_S13",
            card="S1-03",
            message="Consult while paused must fail",
        )


# ---------------------------------------------------------------------------
# 4. Optional Deterministic $0 Gherkin AC in cns_plan_gate.py (Lean 4 #63 Intact)
# ---------------------------------------------------------------------------


def test_gherkin_validator_positive_negative_and_fenced_code_trap() -> None:
    pos = epg.has_valid_gherkin_ac(
        "Given an authenticated user\n"
        "when they submit a valid card\n"
        "- **Then** the gate passes\n"
    )
    assert pos == {
        "ok": True,
        "has_given": True,
        "has_when": True,
        "has_then": True,
        "missing": [],
    }

    neg = epg.has_valid_gherkin_ac(
        "Given a user\nThe system is when-ready and then returns 200.\n"
    )
    assert neg["ok"] is False
    assert neg["has_given"] is True
    assert neg["has_when"] is False
    assert neg["has_then"] is False
    assert neg["missing"] == ["When", "Then"]

    # Fenced code block trap (both ``` and ~~~) MUST NOT count!
    fenced_trap = (
        "## Acceptance\n"
        "See example:\n"
        "```gherkin\n"
        "Given a fenced example\n"
        "When executed\n"
        "Then ignored\n"
        "```\n"
        "~~~\n"
        "Given tilde fenced\n"
        "When executed\n"
        "Then ignored\n"
        "~~~\n"
        "Must work fast.\n"
    )
    trap_res = epg.has_valid_gherkin_ac(fenced_trap)
    assert trap_res["ok"] is False
    assert trap_res["missing"] == ["Given", "When", "Then"]


def test_plan_gate_gherkin_monotonic_escalations_and_lean_signature(tmp_path: Path) -> None:
    # Preserve exact 8-boolean Lean 4 #63 signature & zero network imports
    sig = inspect.signature(epg.evaluate_plan_and_qa_gate)
    assert len(sig.parameters) == 8
    src_tree = ast.parse((FRAMEWORK_DIR / "cns_plan_gate.py").read_text(encoding="utf-8"))
    banned_net = {"urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp"}
    for node in ast.walk(src_tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned_net
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned_net

    # Default OFF
    repo_def, ep_def = _init_repo(tmp_path, "pg_gherkin_def")
    cfg_def = epg.load_plan_gate_config(repo_def)
    assert cfg_def["require_gherkin_ac"] is False
    chk_def = epg.check_plan_gate(repo_def, epic_id="EPIC_001_S13", card_id="S1-01")
    assert chk_def["require_gherkin_ac"] is False
    assert chk_def["gherkin_ac_ok"] is True
    assert chk_def["missing_gherkin_clauses"] == []

    # Helper to create approved spec + card repo
    def _setup_pg_repo(label: str, *, cfg: dict[str, Any], spec_fm: str = "", card_extra: str = "", ac: str = "Works.") -> tuple[Path, Path]:
        r, ed = _init_repo(tmp_path, label, extra_cfg=cfg, acceptance=ac)
        spec_rel = "specs/SPEC.md"
        spec_txt = (f"---\n{spec_fm}---\n" if spec_fm else "") + "# Feature Spec\nDetails only.\n"
        (r / spec_rel).write_text(spec_txt, encoding="utf-8")
        ep = epic_mod.load_epic(ed)
        cp = ep.work / "S1-01.md"
        txt = cp.read_text(encoding="utf-8")
        txt = txt.replace("spec: []\n", f"spec: [{spec_rel}]\n{card_extra}", 1)
        cp.write_text(txt, encoding="utf-8")
        epg.approve_plan_gate(r, epic_id="EPIC_001_S13", card_id="S1-01", actor="owner", actor_kind="human")
        return r, cp

    # 1. Repo config plan_gate.require_gherkin_ac: true
    r_repo, cp_repo = _setup_pg_repo("pg_repo_on", cfg={"plan_gate": {"enabled": True, "require_gherkin_ac": True}})
    chk_r = epg.check_plan_gate(r_repo, epic_id="EPIC_001_S13", card_id="S1-01")
    assert chk_r["ok"] is False
    assert chk_r["require_gherkin_ac"] is True
    assert chk_r["gherkin_ac_ok"] is False
    assert chk_r["plan_digest_approved"] is False
    assert chk_r["missing_gherkin_clauses"] == ["Given", "When", "Then"]
    assert any(
        c["check_id"] == "gherkin_ac" and c["status"] == "FAILED" and c["auto_evaluated"] is True
        for c in chk_r["missing_or_stale_checks"]
    )
    # Fix card AC -> passes!
    cp_repo.write_text(
        cp_repo.read_text(encoding="utf-8").replace("Works.", "Given X\nWhen Y\nThen Z"),
        encoding="utf-8",
    )
    chk_r_ok = epg.check_plan_gate(r_repo, epic_id="EPIC_001_S13", card_id="S1-01")
    assert chk_r_ok["ok"] is True
    assert chk_r_ok["gherkin_ac_ok"] is True
    assert chk_r_ok["missing_gherkin_clauses"] == []

    # 2. Master policy monotonic OR
    r_mp, _ = _setup_pg_repo("pg_mp_on", cfg={"plan_gate": {"enabled": True, "require_gherkin_ac": False}})
    chk_mp = epg.check_plan_gate(
        r_mp,
        epic_id="EPIC_001_S13",
        card_id="S1-01",
        master_policy={"plan_gate": {"require_gherkin_ac": True}},
    )
    assert chk_mp["ok"] is False
    assert chk_mp["require_gherkin_ac"] is True
    assert chk_mp["gherkin_ac_ok"] is False

    # 3. Spec frontmatter require_gherkin_ac: true
    r_sp, _ = _setup_pg_repo("pg_spec_on", cfg={"plan_gate": {"enabled": False}}, spec_fm="require_gherkin_ac: true\n")
    chk_sp = epg.check_plan_gate(r_sp, epic_id="EPIC_001_S13", card_id="S1-01")
    assert chk_sp["gate_active"] is True
    assert chk_sp["require_gherkin_ac"] is True
    assert chk_sp["gherkin_ac_ok"] is False
    assert chk_sp["ok"] is False

    # 4. Card tag gherkin-ac-required in CARD_TAG_ESCALATIONS
    assert "gherkin-ac-required" in epg.CARD_TAG_ESCALATIONS
    r_tag, cp_tag = _setup_pg_repo(
        "pg_tag_on",
        cfg={"plan_gate": {"enabled": False}},
        card_extra="tags: [gherkin-ac-required]\n",
    )
    chk_tag = epg.check_plan_gate(r_tag, epic_id="EPIC_001_S13", card_id="S1-01")
    assert chk_tag["gate_active"] is True
    assert chk_tag["require_gherkin_ac"] is True
    assert chk_tag["gherkin_ac_ok"] is False

    # 5. Card ac_format: gherkin
    r_fmt, _ = _setup_pg_repo(
        "pg_fmt_on",
        cfg={"plan_gate": {"enabled": False}},
        card_extra="ac_format: gherkin\n",
    )
    chk_fmt = epg.check_plan_gate(r_fmt, epic_id="EPIC_001_S13", card_id="S1-01")
    assert chk_fmt["gate_active"] is True
    assert chk_fmt["require_gherkin_ac"] is True
    assert chk_fmt["gherkin_ac_ok"] is False
