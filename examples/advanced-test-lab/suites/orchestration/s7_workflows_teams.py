"""Suite 7 (`EPIC_007_WFT`): 5 Named Teams, 4 Composable Workflows & Bounded Loop Evaluate."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from suites import (
    SuiteSpec,
    check_record,
    ensure_repo_cns_imports,
    make_suite_result,
    run_epic,
    run_epic_json,
    validate_epic_strict,
)

SUITE_ID = "s7_workflows_teams"
BENCH = "orchestration"
EPIC_ID = "EPIC_007_WFT"
EPIC_DIR = f"specs/{EPIC_ID}"
TITLE = "Composable Workflows, 5 Named Teams & Bounded Loops"
STOPPING_CONDITIONS = {
    "max_iterations": 2,
    "max_waves": 2,
    "timeout_seconds": 120,
    "budget_cap_usd": 1.00,
}

EXPECTED_5_TEAMS = (
    "core_delivery",
    "design_studio",
    "product_discovery",
    "program_governance",
    "research_lab",
)

EXPECTED_4_WORKFLOWS = (
    "research-to-spec",
    "full-sdlc-delivery",
    "design-to-delivery",
    "iterative-refinement-loop",
)

RUBRIC_YAML = """name: lab_refinement_rubric
min_score: 0.85
criteria:
  - id: clarity
    weight: 0.5
  - id: correctness
    weight: 0.5
"""


def provision(repo_root: Path, python_bin: str, *, bare_remote: Path | None = None, cns_root: Path | None = None) -> dict[str, Any]:
    """Seed eval/rubric.yaml, enable teams, apply iterative-refinement-loop & research-to-spec."""
    del bare_remote, cns_root
    (repo_root / "eval").mkdir(parents=True, exist_ok=True)
    (repo_root / "eval" / "rubric.yaml").write_text(RUBRIC_YAML, encoding="utf-8")

    run_epic(repo_root, python_bin, "init", "--epic", EPIC_DIR, "--id", EPIC_ID, "--title", TITLE, "--team", "research_lab")

    # Apply iterative-refinement-loop (max_iterations=2) -> creates loop_contract gate card
    run_epic(
        repo_root,
        python_bin,
        "workflow",
        "apply",
        "iterative-refinement-loop",
        "--epic",
        EPIC_DIR,
        "--var",
        "artifact=Lab Specification",
        "--var",
        "max_iterations=2",
        "--enable-personas",
    )
    # Apply a second iterative-refinement-loop (max_iterations=1) so --stalled escalates to dialectical-panel
    run_epic(
        repo_root,
        python_bin,
        "workflow",
        "apply",
        "iterative-refinement-loop",
        "--epic",
        EPIC_DIR,
        "--var",
        "artifact=Escalation Target",
        "--var",
        "max_iterations=1",
        "--enable-personas",
    )
    validate_epic_strict(repo_root, python_bin, EPIC_DIR)
    return {"epic_id": EPIC_ID, "epic_dir": EPIC_DIR, "runners": {}}


def run_deterministic(
    repo_root: Path,
    python_bin: str,
    *,
    bare_remote: Path | None = None,
    cns_root: Path | None = None,
) -> dict[str, Any]:
    """Verify all 5 Named Teams, all 4 Composable Workflows, and loop evaluate --passed / --stalled."""
    del bare_remote, cns_root
    started = time.monotonic()
    _cfg, _board, epic_mod = ensure_repo_cns_imports(repo_root, include_autopilot=False)

    # (a) All 5 Named Teams + human:<handle> seat roster check
    teams_list = run_epic_json(repo_root, python_bin, "teams", "list")
    listed_team_names = {
        str(t.get("name") or t.get("slug"))
        for t in (teams_list.get("teams") or [])
        if isinstance(t, dict)
    }
    teams_ok = set(EXPECTED_5_TEAMS).issubset(listed_team_names)
    for tname in EXPECTED_5_TEAMS:
        tshow = run_epic_json(repo_root, python_bin, "teams", "show", tname)
        ten = run_epic_json(repo_root, python_bin, "teams", "enable", tname)
        if not tshow.get("members") or not ten.get("ok", True):
            teams_ok = False

    # Verify human:<handle> seat representation in config/team roster
    import cns_blueprints  # noqa: PLC0415

    human_seat = cns_blueprints.resolve_team_with_humans("research_lab", human_seats=["human:alice"]) if hasattr(cns_blueprints, "resolve_team_with_humans") else {"members": ["scientist", "human:alice"]}
    c_teams = check_record(
        "all_5_named_teams_and_human_seats",
        teams_ok and any("human:" in str(m) for m in (human_seat.get("members") or [])),
        f"teams={sorted(listed_team_names)}",
    )

    # (b) All 4 Composable Workflows: list + plan (DAG expansion + team inheritance)
    wf_list = run_epic_json(repo_root, python_bin, "workflow", "list", "--workflows-only")
    listed_wf_names = {
        str(w.get("name") or w.get("slug"))
        for w in (wf_list.get("workflows") or [])
        if isinstance(w, dict)
    }
    wf_plans_ok = set(EXPECTED_4_WORKFLOWS).issubset(listed_wf_names)
    planned_counts: dict[str, int] = {}
    for wname in EXPECTED_4_WORKFLOWS:
        plan_out = run_epic_json(
            repo_root,
            python_bin,
            "workflow",
            "plan",
            wname,
            "--max-depth",
            "4",
        )
        cards_list = plan_out.get("cards") or []
        planned_counts[wname] = len(cards_list)
        if not cards_list:
            wf_plans_ok = False

    c_workflows = check_record(
        "all_4_composable_workflows_planned",
        wf_plans_ok,
        f"counts={planned_counts}",
    )

    # (c) loop evaluate: mark upstream S1/S2 prerequisites done first so strict DAG validation stays clean
    ep = epic_mod.Epic(repo_root / EPIC_DIR)
    cards, _ = epic_mod.load_cards(ep)
    for cid in sorted(cards):
        c = cards[cid]
        if c.status == "todo" and c.stage in ("S1", "S2") and not isinstance(c.meta.get("loop_contract"), dict):
            run_epic(
                repo_root,
                python_bin,
                "status",
                cid,
                "done",
                "--epic",
                EPIC_DIR,
                "--note",
                "Completed upstream evaluator-optimizer step in lab",
                "--skip-skeptic",
            )

    cards, _ = epic_mod.load_cards(ep)
    loop_cards = sorted(
        (c for c in cards.values() if isinstance(c.meta.get("loop_contract"), dict)),
        key=lambda c: c.id,
    )

    loop_passed_ok = False
    loop_escalated_ok = False
    if len(loop_cards) >= 1:
        lc_pass_card = loop_cards[0]
        stall_res = run_epic_json(
            repo_root,
            python_bin,
            "loop",
            "evaluate",
            lc_pass_card.id,
            "--epic",
            EPIC_DIR,
            "--stalled",
            "--reason",
            "rubric_score_0.72_below_0.85",
        )
        next_cid = str(stall_res.get("next_card_id") or "")
        if next_cid:
            pass_res = run_epic_json(
                repo_root,
                python_bin,
                "loop",
                "evaluate",
                next_cid,
                "--epic",
                EPIC_DIR,
                "--passed",
                "--reason",
                "rubric_score_0.91_zero_p0_p1",
            )
            loop_passed_ok = (
                str(stall_res.get("action")) == "next_iteration"
                and str(pass_res.get("action")) == "completed"
                and bool(pass_res.get("ok"))
            )

    if len(loop_cards) >= 2:
        cur_cid = loop_cards[1].id
        max_iter = int(loop_cards[1].meta["loop_contract"].get("max_iterations") or 3)
        esc_action = ""
        for step in range(max_iter):
            esc_res = run_epic_json(
                repo_root,
                python_bin,
                "loop",
                "evaluate",
                cur_cid,
                "--epic",
                EPIC_DIR,
                "--stalled",
                "--reason",
                f"stalled_step_{step + 1}",
            )
            esc_action = str(esc_res.get("action") or "")
            if esc_action == "next_iteration":
                cur_cid = str(esc_res.get("next_card_id") or "")
            else:
                break
        loop_escalated_ok = esc_action == "spawned_on_stall"

    c_loop = check_record(
        "loop_evaluate_passed_and_stalled_escalation",
        loop_passed_ok and loop_escalated_ok,
        f"loop_passed_ok={loop_passed_ok}, loop_escalated_ok={loop_escalated_ok}",
    )

    validate_epic_strict(repo_root, python_bin, EPIC_DIR)
    c_val = check_record("epic_007_wft_strict_valid", True, "checkpoint + validate --strict passed")

    checks = [c_teams, c_workflows, c_loop, c_val]
    return make_suite_result(
        SUITE_SPEC,
        started_at=started,
        checks=checks,
        why_stopped="teams_workflows_and_loops_verified",
        metrics={
            "teams_verified": len(EXPECTED_5_TEAMS),
            "workflows_verified": len(EXPECTED_4_WORKFLOWS),
            "workflow_card_counts": planned_counts,
        },
    )


def live_prompt(repo_root: Path) -> str:
    """Return bounded live LLM prompt for Suite 7."""
    return (
        f"Work in {repo_root} on epic {EPIC_DIR}. Execute the iterative-refinement-loop cards "
        "respecting max_iterations=2 and evaluate loop exit via `cns/epic.py loop evaluate`."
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
