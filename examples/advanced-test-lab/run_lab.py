#!/usr/bin/env python3
"""Run the SwarmCNS Advanced Test Lab in `$0` deterministic or bounded live LLM mode.

Mode 1 (``--mode deterministic``):
  Executes all selected suites completely offline at $0.00 in < 60 seconds,
  performing real Git worktree edits, seeded test failure -> 3A self-heal,
  mathematical derivation verification, deliberate owns_paths rejection,
  <= 5s kill-switch timing, concurrent claim races, remote CAS leases,
  dialectical panels, 13-persona containment, 5 teams, 4 composable workflows,
  and loop evaluations.

Mode 2 (``--mode live``):
  Refuses to launch unless explicit hard stopping bounds (``--budget-cap-usd``,
  ``--max-waves``, ``--timeout``) are supplied, and refuses
  ``--budget-cap-usd > 10.0`` without ``--allow-high-budget``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

LAB_DIR = Path(__file__).resolve().parent
CNS_ROOT = LAB_DIR.parents[1]
for _p in (LAB_DIR, CNS_ROOT / "framework", CNS_ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from create_lab import VALID_BENCHES, create_lab, load_bench_suites  # noqa: E402
from suites import (  # noqa: E402
    check_record,
    ensure_repo_cns_imports,
    import_autopilot_module,
    reset_cns_caches,
    restore_process_cns_state,
    run_epic,
    snapshot_process_cns_state,
    write_0600_json,
)

LIVE_RUNNERS = ("codex", "claude-code", "antigravity", "opencode", "custom-local")
MAX_SAFE_LIVE_BUDGET_USD = 10.0


def validate_live_bounds(
    *,
    budget_cap_usd: float | None,
    allow_high_budget: bool,
    max_waves: int | None,
    timeout: float | None,
    max_cards: int,
    max_wall_minutes: float,
) -> tuple[bool, str]:
    """Fail-closed validation of mandatory hard stopping conditions for ``--mode live``."""
    if budget_cap_usd is None or float(budget_cap_usd) <= 0.0:
        return False, "Missing or non-positive --budget-cap-usd (required for --mode live)"
    if float(budget_cap_usd) > MAX_SAFE_LIVE_BUDGET_USD and not allow_high_budget:
        return False, (
            f"Refusing --budget-cap-usd={budget_cap_usd:.2f} > ${MAX_SAFE_LIVE_BUDGET_USD:.2f} "
            "without explicit --allow-high-budget"
        )
    if max_waves is None or int(max_waves) < 1:
        return False, "Missing or invalid --max-waves (must be >= 1 for --mode live)"
    if timeout is None or float(timeout) <= 0.0:
        return False, "Missing or non-positive --timeout (required for --mode live)"
    if int(max_cards) < 1:
        return False, "Invalid --max-cards (must be >= 1)"
    if float(max_wall_minutes) <= 0.0:
        return False, "Invalid --max-wall-minutes (must be > 0)"
    return True, "ok"


def _run_cross_seam_check(repo_root: Path, python_bin: str) -> dict[str, Any]:
    """Verify `--bench all` integration seam: Autopilot driving a research_lab epic with human-gate shielding."""
    started = time.monotonic()
    _cfg, _board, epic_mod = ensure_repo_cns_imports(repo_root, include_autopilot=True)
    autopilot = import_autopilot_module()

    # Check EPIC_007_WFT awaiting: owner human-gate shielding vs EPIC_002_RES read-only persona routing
    ep_wft = epic_mod.Epic(repo_root / "specs" / "EPIC_007_WFT")
    cards_wft, _ = epic_mod.load_cards(ep_wft)
    human_gate = next((c for c in cards_wft.values() if bool(c.opt("awaiting"))), None)

    shield_ok = False
    shield_reason = "no_human_gate_found"
    if human_gate is not None:
        gate_res = autopilot.dispatch_epic(
            repo_root,
            epic_path="specs/EPIC_007_WFT",
            card_id=human_gate.id,
            dry_run=True,
            profile_name="engineer",
            runner_name="dry-run",
        )
        shield_reason = str(gate_res.get("gate_reason") or "")
        shield_ok = (not gate_res.get("gate_allowed")) and shield_reason == "deny_awaiting_human"

    # Also verify dry-run preview on EPIC_007_WFT research_lab epic respects persona routing
    preview_res = autopilot.dispatch_epic(
        repo_root,
        epic_path="specs/EPIC_007_WFT",
        dry_run=True,
        profile_name="engineer",
        runner_name="dry-run",
    )
    dispatched_previews = preview_res.get("dispatched") or []
    human_ids = {c.id for c in cards_wft.values() if bool(c.opt("awaiting"))}
    no_human_claimed = all(str(item.get("card_id")) not in human_ids for item in dispatched_previews)

    checks = [
        check_record("cross_seam_awaiting_human_shielded", shield_ok, f"reason={shield_reason}"),
        check_record("cross_seam_autopilot_skips_human_gates", no_human_claimed, f"previews={len(dispatched_previews)}"),
    ]
    all_passed = all(c["passed"] for c in checks)
    return {
        "suite_id": "cross_seam_autopilot_orchestration",
        "bench": "all",
        "epic_id": "EPIC_007_WFT",
        "title": "Cross-Seam Integration: Autopilot + Orchestration Human-Gate Shield",
        "status": "passed" if all_passed else "failed",
        "passed": all_passed,
        "cost_usd": 0.0,
        "wall_seconds": round(time.monotonic() - started, 3),
        "why_stopped": "cross_seam_verified",
        "checks": checks,
        "checks_passed": sum(1 for c in checks if c["passed"]),
        "checks_total": len(checks),
        "metrics": {"human_gate_cards": len(human_ids)},
    }


def render_scorecard_markdown(scorecard: dict[str, Any]) -> str:
    """Render structured Telemetry Scorecard Markdown summary."""
    lines = [
        "# SwarmCNS Advanced Test Lab — Telemetry Scorecard",
        "",
        f"- **Mode:** `{scorecard['mode']}`",
        f"- **Bench:** `{scorecard['bench']}`",
        f"- **Overall Passed:** `{scorecard['passed']}`",
        f"- **Total Cost (USD):** `${scorecard['total_cost_usd']:.4f}`",
        f"- **Total Wall Seconds:** `{scorecard['total_wall_seconds']:.3f}s`",
        "",
        "| Suite | Bench | Epic | Status | Checks | Cost (USD) | Wall (s) | Why Stopped |",
        "| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |",
    ]
    for s in scorecard.get("suites", []):
        lines.append(
            f"| `{s['suite_id']}` | `{s['bench']}` | `{s['epic_id']}` | **{s['status']}** | "
            f"{s['checks_passed']}/{s['checks_total']} | ${s['cost_usd']:.4f} | "
            f"{s['wall_seconds']:.3f} | `{s['why_stopped']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def _run_live_suite(
    sp: Any,
    *,
    repo_root: Path,
    python_bin: str,
    runner_name: str,
    budget_cap_usd: float,
    max_waves: int,
    max_cards: int,
    timeout: float,
) -> dict[str, Any]:
    """Execute one bounded live LLM trial via `epic.py dispatch`."""
    started = time.monotonic()
    proc = run_epic(
        repo_root,
        python_bin,
        "dispatch",
        "--epic",
        f"specs/{sp.epic_id}",
        "--multi-wave",
        "--max-waves",
        str(max_waves),
        "--max-workers",
        "1",
        "--profile",
        "engineer",
        "--runner",
        runner_name,
        "--budget-cap-usd",
        str(budget_cap_usd),
        "--timeout",
        str(timeout),
        "--json",
        timeout=max(30.0, float(timeout) + 30.0),
        check=False,
    )
    payload: dict[str, Any] = {}
    try:
        payload = json.loads((proc.stdout or "").strip() or "{}")
    except json.JSONDecodeError:
        payload = {"raw_stdout": (proc.stdout or "")[:500], "raw_stderr": (proc.stderr or "")[:500]}

    dispatched_cnt = int(payload.get("total_dispatched") or len(payload.get("dispatched") or []))
    within_card_cap = dispatched_cnt <= max_cards
    ok = proc.returncode == 0 and bool(payload.get("ok", False)) and within_card_cap
    why = str(payload.get("gate_reason") or (f"exit_{proc.returncode}" if proc.returncode != 0 else "completed"))
    blocked = why.startswith("deny_") or "missing_runner" in why or proc.returncode != 0 and not ok
    checks = [
        check_record("live_dispatch_ok", ok, f"rc={proc.returncode}, gate={why}"),
        check_record("within_max_cards", within_card_cap, f"dispatched={dispatched_cnt}/{max_cards}"),
    ]
    return {
        "suite_id": sp.suite_id,
        "bench": sp.bench,
        "epic_id": sp.epic_id,
        "title": sp.title,
        "status": "passed" if ok else ("blocked" if blocked else "failed"),
        "passed": ok,
        "cost_usd": round(float(payload.get("cost_usd") or 0.0), 4),
        "wall_seconds": round(time.monotonic() - started, 3),
        "why_stopped": why,
        "checks": checks,
        "checks_passed": sum(1 for c in checks if c["passed"]),
        "checks_total": len(checks),
        "metrics": {
            "runner": runner_name,
            "waves_executed": payload.get("waves_executed", 0),
            "dispatched": dispatched_cnt,
            "prompt": sp.live_prompt(repo_root),
        },
    }


def run_lab(
    *,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
    bench: str = "all",
    suite_filter: str | None = None,
    mode: str = "deterministic",
    with_bare_remote: bool = False,
    runner: str = "codex",
    budget_cap_usd: float | None = None,
    allow_high_budget: bool = False,
    max_waves: int | None = None,
    max_cards: int = 3,
    timeout: float | None = None,
    max_wall_minutes: float = 15.0,
    scorecard_json: Path | None = None,
    scorecard_md: Path | None = None,
    python_bin: str = sys.executable,
) -> dict[str, Any]:
    """Run selected bench/suites in deterministic ($0) or bounded live mode."""
    if mode not in ("deterministic", "live"):
        raise ValueError(f"Unsupported mode {mode!r}; expected deterministic or live")

    if mode == "live":
        bounds_ok, bounds_err = validate_live_bounds(
            budget_cap_usd=budget_cap_usd,
            allow_high_budget=allow_high_budget,
            max_waves=max_waves,
            timeout=timeout,
            max_cards=max_cards,
            max_wall_minutes=max_wall_minutes,
        )
        if not bounds_ok:
            raise ValueError(bounds_err)
        if runner not in LIVE_RUNNERS:
            raise ValueError(f"Unsupported live runner {runner!r}; expected one of {', '.join(LIVE_RUNNERS)}")

    suites = load_bench_suites(bench)
    if suite_filter:
        suites = [s for s in suites if s.suite_id == suite_filter]
        if not suites:
            raise ValueError(f"Suite {suite_filter!r} not found under bench {bench!r}")

    started_total = time.monotonic()
    saved_state = snapshot_process_cns_state()
    temp_ctx: tempfile.TemporaryDirectory[str] | None = None
    try:
        if repo_root is not None:
            lab_root = repo_root.expanduser().resolve()
            manifest_file = lab_root / ".cns-local" / "lab_manifest.json"
            bare_remote = None
            if manifest_file.is_file():
                m = json.loads(manifest_file.read_text(encoding="utf-8"))
                if m.get("bare_remote"):
                    bare_remote = Path(m["bare_remote"])
        elif output_dir is not None:
            manifest = create_lab(output_dir, bench=bench, with_bare_remote=with_bare_remote, python_bin=python_bin)
            lab_root = Path(manifest["repo_root"])
            bare_remote = Path(manifest["bare_remote"]) if manifest.get("bare_remote") else None
        else:
            temp_ctx = tempfile.TemporaryDirectory(prefix="cns-advanced-lab-")
            tmp_dest = Path(temp_ctx.name) / "lab"
            manifest = create_lab(tmp_dest, bench=bench, with_bare_remote=with_bare_remote, python_bin=python_bin)
            lab_root = Path(manifest["repo_root"])
            bare_remote = Path(manifest["bare_remote"]) if manifest.get("bare_remote") else None

        reset_cns_caches()
        results: list[dict[str, Any]] = []
        wall_budget_secs = float(max_wall_minutes) * 60.0

        for sp in suites:
            if mode == "live" and (time.monotonic() - started_total) >= wall_budget_secs:
                results.append(
                    {
                        "suite_id": sp.suite_id,
                        "bench": sp.bench,
                        "epic_id": sp.epic_id,
                        "title": sp.title,
                        "status": "blocked",
                        "passed": False,
                        "cost_usd": 0.0,
                        "wall_seconds": 0.0,
                        "why_stopped": "max_wall_minutes_reached",
                        "checks": [check_record("wall_budget_ok", False, "max_wall_minutes_reached")],
                        "checks_passed": 0,
                        "checks_total": 1,
                        "metrics": {},
                    }
                )
                continue

            if mode == "deterministic":
                res = sp.run_deterministic(lab_root, python_bin, bare_remote=bare_remote, cns_root=CNS_ROOT)
            else:
                res = _run_live_suite(
                    sp,
                    repo_root=lab_root,
                    python_bin=python_bin,
                    runner_name=runner,
                    budget_cap_usd=float(budget_cap_usd or 0.0),
                    max_waves=int(max_waves or 1),
                    max_cards=int(max_cards),
                    timeout=float(timeout or 180.0),
                )
            results.append(res)

        if mode == "deterministic" and bench == "all" and not suite_filter:
            results.append(_run_cross_seam_check(lab_root, python_bin))

        total_wall = round(time.monotonic() - started_total, 3)
        total_cost = round(sum(float(r.get("cost_usd") or 0.0) for r in results), 4)
        overall_passed = bool(results) and all(bool(r.get("passed")) for r in results)

        scorecard = {
            "schema_version": 1,
            "mode": mode,
            "bench": bench,
            "repo_root": str(lab_root),
            "passed": overall_passed,
            "total_cost_usd": total_cost,
            "total_wall_seconds": total_wall,
            "suites_passed": sum(1 for r in results if r.get("passed")),
            "suites_total": len(results),
            "suites": results,
        }
        md_text = render_scorecard_markdown(scorecard)
        scorecard["scorecard_markdown"] = md_text

        if temp_ctx is None:
            sc_dir = lab_root / ".cns-local" / "scorecards"
            write_0600_json(sc_dir / "scorecard.json", scorecard)
            (sc_dir / "scorecard.md").write_text(md_text, encoding="utf-8")
            if os.name != "nt":
                os.chmod(sc_dir / "scorecard.md", 0o600)

        if scorecard_json is not None:
            scorecard_json.parent.mkdir(parents=True, exist_ok=True)
            scorecard_json.write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8")
        if scorecard_md is not None:
            scorecard_md.parent.mkdir(parents=True, exist_ok=True)
            scorecard_md.write_text(md_text, encoding="utf-8")

        return scorecard
    finally:
        restore_process_cns_state(saved_state)
        if temp_ctx is not None:
            temp_ctx.cleanup()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the SwarmCNS Advanced Test Lab ($0 deterministic or bounded live LLM).")
    parser.add_argument("--repo", type=Path, default=None, help="Existing disposable lab repository (creates temp lab if omitted)")
    parser.add_argument("--output", type=Path, default=None, help="Optional persistent output directory when creating a fresh lab")
    parser.add_argument("--bench", default="all", choices=VALID_BENCHES, help="Bench to run (autopilot, orchestration, all)")
    parser.add_argument("--suite", default=None, help="Optional single suite ID to run")
    parser.add_argument("--mode", default="deterministic", choices=("deterministic", "live"), help="Execution mode")
    parser.add_argument("--with-bare-remote", dest="with_bare_remote", action="store_true", help="Provision bare remote when creating temp lab")
    parser.add_argument("--runner", default="codex", help=f"Live runner ({', '.join(LIVE_RUNNERS)})")
    parser.add_argument("--budget-cap-usd", dest="budget_cap_usd", type=float, default=None, help="Mandatory USD budget cap for --mode live")
    parser.add_argument("--allow-high-budget", dest="allow_high_budget", action="store_true", help="Explicitly allow --budget-cap-usd > 10.0")
    parser.add_argument("--max-waves", dest="max_waves", type=int, default=None, help="Mandatory max waves cap for --mode live")
    parser.add_argument("--max-cards", dest="max_cards", type=int, default=3, help="Max cards per suite for --mode live (default: 3)")
    parser.add_argument("--timeout", type=float, default=None, help="Mandatory per-turn timeout seconds for --mode live")
    parser.add_argument("--max-wall-minutes", dest="max_wall_minutes", type=float, default=15.0, help="Total live run wall-clock cap in minutes")
    parser.add_argument("--scorecard-json", dest="scorecard_json", type=Path, default=None, help="Write JSON scorecard to path")
    parser.add_argument("--scorecard-md", dest="scorecard_md", type=Path, default=None, help="Write Markdown scorecard to path")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON scorecard to stdout")
    args = parser.parse_args(argv)

    try:
        scorecard = run_lab(
            repo_root=args.repo,
            output_dir=args.output,
            bench=args.bench,
            suite_filter=args.suite,
            mode=args.mode,
            with_bare_remote=args.with_bare_remote,
            runner=args.runner,
            budget_cap_usd=args.budget_cap_usd,
            allow_high_budget=args.allow_high_budget,
            max_waves=args.max_waves,
            max_cards=args.max_cards,
            timeout=args.timeout,
            max_wall_minutes=args.max_wall_minutes,
            scorecard_json=args.scorecard_json,
            scorecard_md=args.scorecard_md,
        )
    except (ValueError, FileExistsError) as exc:
        if args.as_json:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(scorecard, indent=2))
    else:
        print(scorecard["scorecard_markdown"])
    return 0 if scorecard.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
