"""Suite 3 (`EPIC_003_AUT`): Autonomy Levels, Canary, Policy Studio Shadow/Enforced & Human Wait."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from suites import (
    SuiteSpec,
    check_record,
    ensure_repo_cns_imports,
    make_suite_result,
    reset_lab_budget_state,
    run_epic,
    run_epic_json,
    validate_epic_strict,
)

SUITE_ID = "s3_autonomy_dials"
BENCH = "autopilot"
EPIC_ID = "EPIC_003_AUT"
EPIC_DIR = f"specs/{EPIC_ID}"
TITLE = "Autonomy Levels & Governance Dials Matrix"
STOPPING_CONDITIONS = {
    "max_waves": 2,
    "max_cards": 5,
    "timeout_seconds": 120,
    "budget_cap_usd": 1.00,
}

DIALS_TARGET_PY = '''"""Minimal target module for Autonomy Dials verification."""

from __future__ import annotations


def ping_status(tag: str) -> str:
    return f"ok:{tag}"
'''

TEST_DIALS_TARGET_PY = '''"""Tests for dials_target."""

from __future__ import annotations

from app.dials_target import ping_status


def test_ping_status() -> None:
    assert ping_status("lab") == "ok:lab"
'''

RUNNER_S3_PY = '''#!/usr/bin/env python3
"""Deterministic runner for S3 multi-wave cards."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    prompt = sys.stdin.read()
    wt = Path(os.environ.get("CNS_WORKTREE_PATH") or os.getcwd())
    marker = wt / "app" / "dials_target.py"
    text = marker.read_text(encoding="utf-8")
    for cid in ("S1-21", "S1-22", "S1-23", "S1-24", "S1-25"):
        if cid in prompt:
            tag = cid.lower().replace("-", "_")
            marker.write_text(text + f"\\n# touched_{tag}\\n", encoding="utf-8")
            break
    else:
        marker.write_text(text + "\\n# touched_wave\\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

SHADOW_MANDATE_YAML = """schema_version: 1
id: lab-autonomy-shadow
enforcement_mode: shadow
dials:
  auto_pr: "off"
rules:
  - id: R-AUT-SHADOW-01
    description: "Shadow audit deny rule for lab verification"
    verdict: deny
    when:
      field: action
      op: eq
      value: autopilot_dispatch
"""

ENFORCED_MANDATE_YAML = """schema_version: 1
id: lab-autonomy-enforced
enforcement_mode: enforced
dials:
  auto_pr: "off"
rules:
  - id: R-AUT-ENFORCED-01
    description: "Enforced policy deny rule for lab verification"
    verdict: deny
    when:
      field: action
      op: eq
      value: autopilot_dispatch
"""


def provision(repo_root: Path, python_bin: str, *, bare_remote: Path | None = None, cns_root: Path | None = None) -> dict[str, Any]:
    """Seed target files, 5 cards, and blocking DEC-003-01 for EPIC_003_AUT."""
    del bare_remote, cns_root
    (repo_root / "app" / "dials_target.py").write_text(DIALS_TARGET_PY, encoding="utf-8")
    (repo_root / "tests" / "test_dials_target.py").write_text(TEST_DIALS_TARGET_PY, encoding="utf-8")

    runners_dir = repo_root / ".cns-local" / "runners"
    runners_dir.mkdir(parents=True, exist_ok=True)
    runner_path = runners_dir / "s3_runner.py"
    runner_path.write_text(RUNNER_S3_PY, encoding="utf-8")

    run_epic(repo_root, python_bin, "init", "--epic", EPIC_DIR, "--id", EPIC_ID, "--title", TITLE)
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-21",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--title",
        "Autonomy tier 1: basic profile dry/deny boundary check",
        "--owns-paths",
        "app/dials_target.py",
        "--scope",
        "Exercise basic capability profile boundary.",
        "--acceptance",
        "basic profile denies invoke_local_runner / spawn_worktree cleanly.",
    )
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-22",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--depends-on",
        "S1-21",
        "--title",
        "Autonomy tier 2: canary-clamped wave-1 execution",
        "--owns-paths",
        "app/dials_target.py",
        "--scope",
        "Execute Wave 1 with Canary active (max_workers=1, max_waves=1).",
        "--acceptance",
        "Canary clamps multi-wave to 1 wave and 1 worker.",
    )
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-23",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--depends-on",
        "S1-22",
        "--title",
        "Autonomy tier 3: canary-unlock multi-wave wave 1",
        "--owns-paths",
        "app/dials_target.py",
        "--scope",
        "Execute Wave 1 after canary-unlock.",
        "--acceptance",
        "S1-23 completes in Wave 1 of multi-wave.",
    )
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-24",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--depends-on",
        "S1-23",
        "--title",
        "Autonomy tier 3: canary-unlock multi-wave wave 2",
        "--owns-paths",
        "app/dials_target.py",
        "--scope",
        "Execute Wave 2 after S1-23 completes.",
        "--acceptance",
        "S1-24 completes in Wave 2 of multi-wave.",
    )
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-25",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--depends-on",
        "S1-24",
        "--title",
        "Autonomy tier 4: blocking DEC-* and wait-human / resume-human gate",
        "--owns-paths",
        "app/dials_target.py",
        "--scope",
        "Verify DEC-* blocking and wait-human / resume-human transitions.",
        "--acceptance",
        "wait-human exits 3 while awaiting, and resume-human restores ready state.",
    )
    run_epic(
        repo_root,
        python_bin,
        "decide",
        "register",
        "DEC-003-01",
        "--epic",
        EPIC_ID,
        "--title",
        "Gate S1-25 until human approval is recorded",
        "--blocked-cards",
        "S1-25",
        "--summary",
        "Lab decision gate for Autonomy Dials tier 4.",
    )
    validate_epic_strict(repo_root, python_bin, EPIC_DIR)
    return {
        "epic_id": EPIC_ID,
        "epic_dir": EPIC_DIR,
        "runners": {
            "lab-dials-runner": {
                "command": [python_bin, str(runner_path)],
                "prompt_mode": "stdin",
                "timeout_seconds": 60.0,
                "description": "Deterministic S3 autonomy dials runner.",
            }
        },
    }


def run_deterministic(
    repo_root: Path,
    python_bin: str,
    *,
    bare_remote: Path | None = None,
    cns_root: Path | None = None,
) -> dict[str, Any]:
    """Step progressively through (a) basic, (b) canary, (c) multi-wave, (d) shadow/enforced, (e) DEC + wait-human."""
    del bare_remote, cns_root
    started = time.monotonic()
    reset_lab_budget_state(repo_root, python_bin)
    ensure_repo_cns_imports(repo_root, include_autopilot=True)
    from suites import import_autopilot_module  # noqa: PLC0415

    autopilot = import_autopilot_module()
    import cns_mandates  # noqa: PLC0415

    checks: list[dict[str, Any]] = []
    verify_cmd = [python_bin, "-m", "pytest", "-q", "tests/test_dials_target.py"]
    verifier = lambda _c: {"passed": True, "auditor_model_family": "anthropic_claude"}

    # (a) basic profile refuses runner execution
    basic_res = autopilot.dispatch_epic(
        repo_root,
        epic_path=EPIC_DIR,
        card_id="S1-21",
        profile_name="basic",
        runner_name="lab-dials-runner",
        budget_cap_usd=2.00,
    )
    checks.append(
        check_record(
            "tier_a_basic_profile_denies_runner",
            (not basic_res.get("gate_allowed"))
            and str(basic_res.get("gate_reason")) in ("deny_profile_disallows_card", "deny_profile_capability"),
            f"gate_reason={basic_res.get('gate_reason')}",
        )
    )

    # Complete S1-21 with engineer + canary active (b)
    canary_file = repo_root / ".cns-local" / "canary_state.json"
    canary_file.parent.mkdir(parents=True, exist_ok=True)
    canary_file.write_text(
        json.dumps({"schema_version": 1, "canary_active": True, "reason": "lab_canary_test"}),
        encoding="utf-8",
    )
    if os.name != "nt":
        os.chmod(canary_file, 0o600)
    cns_mandates.clear_governance_cache()

    canary_res = autopilot.dispatch_multi_wave(
        repo_root,
        epic_path=EPIC_DIR,
        max_waves=2,
        max_workers=2,
        profile_name="engineer",
        runner_name="lab-dials-runner",
        budget_cap_usd=2.00,
        spent_usd=0.0,
        strict_v2=True,
        verify_cmd=verify_cmd,
        cross_model_verifier=verifier,
    )
    checks.append(
        check_record(
            "tier_b_canary_clamps_to_wave1",
            bool(canary_res.get("ok"))
            and bool(canary_res.get("canary_active"))
            and int(canary_res.get("effective_max_waves") or 0) == 1
            and "canary_wave1_limit" in (canary_res.get("cap_reasons") or []),
            f"eff_waves={canary_res.get('effective_max_waves')}, reasons={canary_res.get('cap_reasons')}",
        )
    )

    # (c) canary-unlock -> multi-wave (S1-22 wave 1, S1-23 wave 2)
    run_epic(repo_root, python_bin, "autopilot", "canary-unlock", "--actor", "human", "--reason", "lab_unlock")
    cns_mandates.clear_governance_cache()
    mw_res = autopilot.dispatch_multi_wave(
        repo_root,
        epic_path=EPIC_DIR,
        max_waves=2,
        max_workers=2,
        profile_name="engineer",
        runner_name="lab-dials-runner",
        budget_cap_usd=3.00,
        spent_usd=0.0,
        strict_v2=True,
        verify_cmd=verify_cmd,
        cross_model_verifier=verifier,
    )
    checks.append(
        check_record(
            "tier_c_canary_unlock_allows_multi_wave",
            bool(mw_res.get("ok"))
            and (not mw_res.get("canary_active"))
            and int(mw_res.get("waves_executed") or 0) == 2,
            f"waves_executed={mw_res.get('waves_executed')}, canary={mw_res.get('canary_active')}",
        )
    )

    # (d) Policy Studio shadow mode vs enforced mode
    mandates_path = repo_root / "cns" / "mandates.yaml"
    prior_mandates = mandates_path.read_text(encoding="utf-8") if mandates_path.is_file() else None
    try:
        mandates_path.write_text(SHADOW_MANDATE_YAML, encoding="utf-8")
        cns_mandates.clear_governance_cache()
        shadow_ev = cns_mandates.evaluate_policy_shadow_readonly(
            repo_root,
            {"action": "autopilot_dispatch", "card_id": "S1-24", "autonomous": True},
        )
        shadow_log = repo_root / ".cns-local" / "shadow_audit.jsonl"
        shadow_log_ok = shadow_log.is_file() and "R-AUT-SHADOW-01" in shadow_log.read_text(encoding="utf-8")

        mandates_path.write_text(ENFORCED_MANDATE_YAML, encoding="utf-8")
        cns_mandates.clear_governance_cache()
        enforced_ev = cns_mandates.evaluate_policy(
            repo_root,
            {"action": "autopilot_dispatch", "card_id": "S1-24", "autonomous": True},
        )
    finally:
        if prior_mandates is None:
            if mandates_path.is_file():
                mandates_path.unlink()
        else:
            mandates_path.write_text(prior_mandates, encoding="utf-8")
        cns_mandates.clear_governance_cache()

    checks.append(
        check_record(
            "tier_d_shadow_observes_and_enforced_blocks",
            bool(shadow_ev.get("allowed"))
            and str(shadow_ev.get("gate_decision")) == "shadow_observe_only"
            and shadow_log_ok
            and (not enforced_ev.get("allowed"))
            and bool(enforced_ev.get("blocked")),
            f"shadow={shadow_ev.get('gate_decision')}, enforced={enforced_ev.get('gate_decision')}",
        )
    )

    # (e) Blocking DEC-* + wait-human / resume-human
    dec_blocked = autopilot.dispatch_epic(
        repo_root,
        epic_path=EPIC_DIR,
        card_id="S1-25",
        dry_run=True,
        profile_name="engineer",
        runner_name="lab-dials-runner",
    )
    run_epic(
        repo_root,
        python_bin,
        "decide",
        "resolve",
        "DEC-003-01",
        "--resolution",
        "Approved for human-wait check",
        "--actor",
        "human",
    )
    run_epic(
        repo_root,
        python_bin,
        "wait-human",
        "S1-25",
        "--epic",
        EPIC_DIR,
        "--kind",
        "manual_action",
        "--reason",
        "Lab human checkpoint",
        "--actor",
        "agent",
    )
    wait_check_proc = run_epic(repo_root, python_bin, "wait-human", "--check", "--epic", EPIC_DIR, check=False)
    awaiting_blocked = autopilot.dispatch_epic(
        repo_root,
        epic_path=EPIC_DIR,
        card_id="S1-25",
        dry_run=True,
        profile_name="engineer",
        runner_name="lab-dials-runner",
    )
    run_epic(repo_root, python_bin, "resume-human", "S1-25", "--epic", EPIC_DIR, "--actor", "human", "--note", "Resumed")
    clear_check_proc = run_epic(repo_root, python_bin, "wait-human", "--check", "--epic", EPIC_DIR, check=False)

    checks.append(
        check_record(
            "tier_e_dec_and_wait_human_lifecycle",
            str(dec_blocked.get("gate_reason")) == "deny_blocking_decision"
            and wait_check_proc.returncode == 3
            and str(awaiting_blocked.get("gate_reason")) == "deny_awaiting_human"
            and clear_check_proc.returncode == 0,
            f"dec={dec_blocked.get('gate_reason')}, wait_rc={wait_check_proc.returncode}, "
            f"awaiting={awaiting_blocked.get('gate_reason')}, clear_rc={clear_check_proc.returncode}",
        )
    )

    return make_suite_result(
        SUITE_SPEC,
        started_at=started,
        checks=checks,
        why_stopped="all_autonomy_tiers_verified",
        metrics={"tiers_verified": 5},
    )


def live_prompt(repo_root: Path) -> str:
    """Return bounded live LLM prompt for Suite 3."""
    return (
        f"Work in {repo_root} on epic {EPIC_DIR}. Inspect governance and ready cards without overriding "
        "blocking DEC-* or waiting_for_human gates."
    )


SUITE_SPEC = SuiteSpec(
    suite_id=SUITE_ID,
    bench=BENCH,
    epic_id=EPIC_ID,
    title=TITLE,
    stopping_conditions=STOPPING_CONDITIONS,
    provision=provision,
    run_deterministic=run_deterministic,
    live_prompt=live_prompt,
)
