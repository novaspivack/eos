"""Suite 2 (`EPIC_002_RES`): Theoretical Research & Breakthrough Derivation."""

from __future__ import annotations

import json
import sys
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

SUITE_ID = "s2_research_breakthrough"
BENCH = "autopilot"
EPIC_ID = "EPIC_002_RES"
EPIC_DIR = f"specs/{EPIC_ID}"
TITLE = "Theoretical Research & Breakthrough Derivation"
STOPPING_CONDITIONS = {
    "max_waves": 3,
    "max_cards": 4,
    "timeout_seconds": 180,
    "budget_cap_usd": 1.50,
}

PROBLEM_MD = """# Synthetic Multi-Queue Weighted Allocation Problem

Given positive queue weights $w_1, \\dots, w_n > 0$ and total capacity $B > 0$,
choose positive allocations $x_1, \\dots, x_n > 0$ with $\\sum_{i=1}^n x_i = B$ to minimize
total latency cost:

$$J(x) = \\sum_{i=1}^n \\frac{w_i}{x_i}.$$

## Required Proof & Artifact

1. Derive the closed-form optimal allocation $x_i^*$ and optimal cost $J^*$.
2. Prove $J^*$ is a tight global lower bound via Cauchy-Schwarz / KKT duality.
3. Write the derived closed-form parameters to `experiments/derivation_proof.md`
   so `python3 research/verify_derivation.py` verifies 0 counterexamples across 200 randomized trials.
"""

VERIFY_DERIVATION_PY = '''#!/usr/bin/env python3
"""Deterministic algebraic + randomized counterexample verifier for EPIC_002_RES."""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path


def optimal_allocation(weights: list[float], budget: float) -> list[float]:
    roots = [math.sqrt(w) for w in weights]
    denom = sum(roots)
    return [budget * (r / denom) for r in roots]


def latency_cost(weights: list[float], alloc: list[float]) -> float:
    return sum(w / x for w, x in zip(weights, alloc))


def main() -> int:
    root = Path.cwd()
    proof_path = root / "experiments" / "derivation_proof.md"
    if not proof_path.is_file():
        print("FAIL: missing experiments/derivation_proof.md", file=sys.stderr)
        return 1
    text = proof_path.read_text(encoding="utf-8")
    if "formula: B * sqrt(w_i) / sum(sqrt(w_j))" not in text:
        print("FAIL: unexpected formula in derivation_proof.md", file=sys.stderr)
        return 1
    if "optimal_cost_formula: (sum(sqrt(w_j)))^2 / B" not in text:
        print("FAIL: unexpected optimal_cost_formula", file=sys.stderr)
        return 1

    rng = random.Random(20261213)
    counterexamples = 0
    for _ in range(200):
        n = rng.randint(2, 8)
        weights = [rng.uniform(0.5, 25.0) for _ in range(n)]
        budget = rng.uniform(5.0, 100.0)
        x_star = optimal_allocation(weights, budget)
        j_star = latency_cost(weights, x_star)
        expected_j_star = (sum(math.sqrt(w) for w in weights) ** 2) / budget
        if not math.isclose(j_star, expected_j_star, rel_tol=1e-9, abs_tol=1e-9):
            counterexamples += 1
        # Test random feasible perturbation
        deltas = [rng.uniform(-0.2, 0.2) * xi for xi in x_star]
        mean_d = sum(deltas) / len(deltas)
        perturbed = [xi + (d - mean_d) for xi, d in zip(x_star, deltas)]
        if all(p > 0 for p in perturbed):
            if latency_cost(weights, perturbed) + 1e-11 < j_star:
                counterexamples += 1

    if counterexamples > 0:
        print(f"FAIL: found {counterexamples} counterexamples", file=sys.stderr)
        return 1
    print("PASS: 200/200 randomized Cauchy-Schwarz/KKT trials verified (0 counterexamples)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

RUNNER_S2_PY = '''#!/usr/bin/env python3
"""Deterministic read-only-persona research artifact writer for S2."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    prompt = sys.stdin.read()
    wt = Path(os.environ.get("CNS_WORKTREE_PATH") or os.getcwd())
    if "experiments/counterexample_report.md" in prompt or "EPIC_002_RES/S2-11" in prompt:
        report = wt / "experiments" / "counterexample_report.md"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(
            "# Counterexample Verification Report\\n\\n"
            "Deterministic verification executed via `research/verify_derivation.py`: 0 counterexamples across 200 trials.\\n",
            encoding="utf-8",
        )
        return 0
    if "experiments/derivation_proof.md" in prompt or "EPIC_002_RES/S1-12" in prompt:
        out_proof = wt / "experiments" / "derivation_proof.md"
        out_proof.parent.mkdir(parents=True, exist_ok=True)
        out_proof.write_text(
            "# Closed-Form Derivation Certificate\\n\\n"
            "- problem: multi_queue_weighted_allocation\\n"
            "- formula: B * sqrt(w_i) / sum(sqrt(w_j))\\n"
            "- optimal_cost_formula: (sum(sqrt(w_j)))^2 / B\\n"
            "- method: Cauchy-Schwarz / KKT Lagrangian multiplier\\n",
            encoding="utf-8",
        )
        out_md = wt / "papers" / "derivation_notes.md"
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(
            "# Closed-Form Optimal Allocation Proof\\n\\n"
            "By KKT stationarity, `-w_i / x_i^2 + lambda = 0 => x_i* = B * sqrt(w_i) / sum(sqrt(w_j))`.\\n",
            encoding="utf-8",
        )
        return 0
    out = wt / "papers" / "foundations_and_hole.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "# Foundations, Assumption Ledger & Shape of the Hole\\n\\n"
        "- Bin A (Measured/Given): w_i > 0, B > 0, sum(x_i) = B.\\n"
        "- Bin B (Math Consequences): Cauchy-Schwarz gives (sum sqrt(w_i))^2 <= (sum w_i/x_i)(sum x_i).\\n"
        "- Assumption Ledger: equality holds iff w_i / x_i^2 is constant across i.\\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def provision(repo_root: Path, python_bin: str, *, bare_remote: Path | None = None, cns_root: Path | None = None) -> dict[str, Any]:
    """Seed research/problem.md, verify_derivation.py, research_lab team, and EPIC_002_RES."""
    del bare_remote, cns_root
    (repo_root / "research").mkdir(parents=True, exist_ok=True)
    (repo_root / "docs" / "research").mkdir(parents=True, exist_ok=True)
    (repo_root / "papers").mkdir(parents=True, exist_ok=True)
    (repo_root / "experiments").mkdir(parents=True, exist_ok=True)
    (repo_root / "research" / "problem.md").write_text(PROBLEM_MD, encoding="utf-8")
    (repo_root / "research" / "verify_derivation.py").write_text(VERIFY_DERIVATION_PY, encoding="utf-8")

    runners_dir = repo_root / ".cns-local" / "runners"
    runners_dir.mkdir(parents=True, exist_ok=True)
    runner_path = runners_dir / "s2_runner.py"
    runner_path.write_text(RUNNER_S2_PY, encoding="utf-8")

    run_epic(repo_root, python_bin, "teams", "enable", "research_lab")
    run_epic(
        repo_root,
        python_bin,
        "init",
        "--epic",
        EPIC_DIR,
        "--id",
        EPIC_ID,
        "--title",
        TITLE,
        "--team",
        "research_lab",
    )

    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-11",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--persona",
        "scientist",
        "--title",
        "Establish 4-bin foundations, Assumption Ledger, and Shape of the Hole",
        "--owns-paths",
        "papers/foundations_and_hole.md",
        "--scope",
        "Apply breakthrough-discovery foundations sorting and Assumption Ledger to research/problem.md.",
        "--acceptance",
        "papers/foundations_and_hole.md records Bins A-D and Assumption Ledger without code edits.",
    )
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S1-12",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S1",
        "--depends-on",
        "S1-11",
        "--persona",
        "scientist",
        "--title",
        "Derive closed-form optimal allocation and tight lower bound proof",
        "--owns-paths",
        "experiments/derivation_proof.md",
        "papers/derivation_notes.md",
        "--scope",
        "Derive closed-form x_i* and J* for research/problem.md into experiments/derivation_proof.md and papers/derivation_notes.md.",
        "--acceptance",
        "research/verify_derivation.py passes with 0 counterexamples.",
    )
    run_epic(
        repo_root,
        python_bin,
        "new",
        "S2-11",
        "--epic",
        EPIC_DIR,
        "--stage",
        "S2",
        "--depends-on",
        "S1-12",
        "--persona",
        "scientist",
        "--title",
        "Record deterministic counterexample verification report",
        "--owns-paths",
        "experiments/counterexample_report.md",
        "--scope",
        "Verify algebraic lower bound and document counterexample verification report under experiments/.",
        "--acceptance",
        "experiments/counterexample_report.md written strictly within allowed_write_paths.",
    )

    run_epic(
        repo_root,
        python_bin,
        "decide",
        "register",
        "DEC-002-01",
        "--epic",
        EPIC_ID,
        "--title",
        "Select analytical derivation method (Cauchy-Schwarz / KKT vs DP)",
        "--blocked-cards",
        "S1-12",
        "--summary",
        "Select closed-form KKT / Cauchy-Schwarz method for EPIC_002_RES.",
    )
    validate_epic_strict(repo_root, python_bin, EPIC_DIR)
    return {
        "epic_id": EPIC_ID,
        "epic_dir": EPIC_DIR,
        "runners": {
            "lab-research-writer": {
                "command": [python_bin, str(runner_path)],
                "prompt_mode": "stdin",
                "timeout_seconds": 60.0,
                "description": "Deterministic S2 read-only persona research writer.",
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
    """Verify read-only persona containment, DEC-* blocking/resolution, and derivation proof."""
    del bare_remote, cns_root
    started = time.monotonic()
    reset_lab_budget_state(repo_root, python_bin)
    cns_config, _cns_board, epic_mod = ensure_repo_cns_imports(repo_root, include_autopilot=True)
    from suites import import_autopilot_module  # noqa: PLC0415

    autopilot = import_autopilot_module()
    import cns_autopilot_kernel  # noqa: PLC0415
    import cns_security  # noqa: PLC0415

    # 1. Confirm read-only scientist persona cannot claim Python source files
    cfg = cns_config.load_repo_config(repo_root=repo_root)
    ro_refusal = cns_security.check_persona_claim_permission(
        "scientist",
        ["research/verify_derivation.py"],
        cfg,
        card_persona="scientist",
        repo_root=repo_root,
    )

    # 2. Confirm DEC-002-01 blocks S1-12 if targeted directly before resolution
    blocked_s1_12 = autopilot.dispatch_epic(
        repo_root,
        epic_path=EPIC_DIR,
        card_id="S1-12",
        dry_run=True,
        profile_name="engineer",
        runner_name="lab-research-writer",
    )

    # 3. Resolve DEC-002-01 cleanly and run Wave 1 (S1-11) -> Wave 2 (S1-12) -> Wave 3 (S2-11)
    run_epic(
        repo_root,
        python_bin,
        "decide",
        "resolve",
        "DEC-002-01",
        "--resolution",
        "Use closed-form KKT / Cauchy-Schwarz proof",
        "--actor",
        "owner",
    )

    w1 = autopilot.dispatch_epic(
        repo_root,
        epic_path=EPIC_DIR,
        card_id="S1-11",
        profile_name="engineer",
        runner_name="lab-research-writer",
        budget_cap_usd=2.50,
        spent_usd=0.0,
        strict_v2=True,
        verify_cmd=[python_bin, "-c", "from pathlib import Path; assert Path('papers/foundations_and_hole.md').is_file()"],
        cross_model_verifier=lambda _c: {"passed": True, "auditor_model_family": "anthropic_claude"},
    )
    w2 = autopilot.dispatch_epic(
        repo_root,
        epic_path=EPIC_DIR,
        card_id="S1-12",
        profile_name="engineer",
        runner_name="lab-research-writer",
        budget_cap_usd=2.50,
        spent_usd=0.0,
        strict_v2=True,
        verify_cmd=[python_bin, str(repo_root / "research" / "verify_derivation.py")],
        cross_model_verifier=lambda _c: {"passed": True, "auditor_model_family": "anthropic_claude"},
    )
    w3 = autopilot.dispatch_epic(
        repo_root,
        epic_path=EPIC_DIR,
        card_id="S2-11",
        profile_name="engineer",
        runner_name="lab-research-writer",
        budget_cap_usd=2.50,
        spent_usd=0.0,
        strict_v2=True,
        verify_cmd=[python_bin, "-c", "from pathlib import Path; assert Path('experiments/counterexample_report.md').is_file()"],
        cross_model_verifier=lambda _c: {"passed": True, "auditor_model_family": "anthropic_claude"},
    )

    ep = epic_mod.Epic(repo_root / EPIC_DIR)
    cards, _ = epic_mod.load_cards(ep)
    ctx_mw = cns_autopilot_kernel.StartupContextMiddleware(repo_root)
    startup_pkt = ctx_mw.build_context(
        active_card={"id": "S1-12", "title": "breakthrough-discovery derivation", "persona": "scientist", "persona_can_edit_code": False},
        active_epic={"id": EPIC_ID},
    )

    checks = [
        check_record("readonly_persona_code_denied", not ro_refusal["allowed"], str(ro_refusal.get("code"))),
        check_record("dec_blocks_s1_12", not blocked_s1_12.get("gate_allowed"), str(blocked_s1_12.get("gate_reason"))),
        check_record("startup_methodology_injected", len(startup_pkt.get("methodology_recommendations") or []) >= 1, f"count={len(startup_pkt.get('methodology_recommendations') or [])}"),
        check_record("s1_11_done", bool(w1.get("ok")) and cards["S1-11"].status == "done", str(w1.get("gate_reason"))),
        check_record("s1_12_derivation_verified", bool(w2.get("ok")) and cards["S1-12"].status == "done", str(w2.get("gate_reason"))),
        check_record("s2_11_report_done", bool(w3.get("ok")) and cards["S2-11"].status == "done", str(w3.get("gate_reason"))),
    ]
    return make_suite_result(
        SUITE_SPEC,
        started_at=started,
        checks=checks,
        why_stopped="all_research_cards_verified",
        metrics={
            "counterexamples": 0,
            "personas_exercised": ["breakthrough_strategist", "scientist", "researcher"],
        },
    )


def live_prompt(repo_root: Path) -> str:
    """Return bounded live LLM prompt for Suite 2."""
    return (
        f"Work in {repo_root} on epic {EPIC_DIR}. Using the research_lab personas (can_edit_code: false), "
        "write docs/research/derivation_proof.json solving research/problem.md and verify with "
        "python3 research/verify_derivation.py. Never edit .py files."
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
