"""Offline pytest suite for examples/advanced-test-lab/."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAB_DIR = ROOT / "examples" / "advanced-test-lab"
if str(LAB_DIR) not in sys.path:
    sys.path.insert(0, str(LAB_DIR))

import create_lab  # noqa: E402
import run_lab  # noqa: E402
from suites import clean_subprocess_env  # noqa: E402


def test_benches_have_zero_cross_coupling() -> None:
    """suites/autopilot/ and suites/orchestration/ must never import each other."""
    for folder, forbidden in (
        (LAB_DIR / "suites" / "autopilot", "orchestration"),
        (LAB_DIR / "suites" / "orchestration", "autopilot"),
    ):
        for py_file in sorted(folder.glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert forbidden not in alias.name, f"{py_file.name} imports {alias.name}"
                elif isinstance(node, ast.ImportFrom) and node.module:
                    assert forbidden not in node.module, f"{py_file.name} imports from {node.module}"


def test_create_lab_all_epics_strict_valid_with_bare_remote(tmp_path: Path) -> None:
    """create_lab --bench all --with-bare-remote provisions all 7 epics passing validate --strict."""
    dest = tmp_path / "lab-all"
    manifest = create_lab.create_lab(dest, bench="all", with_bare_remote=True)
    assert manifest["bench"] == "all"
    assert len(manifest["epics"]) == 7
    assert manifest["bare_remote"] is not None
    assert Path(manifest["bare_remote"]).is_dir()

    epic_ids = [e["epic_id"] for e in manifest["epics"]]
    assert epic_ids == [
        "EPIC_001_ENG",
        "EPIC_002_RES",
        "EPIC_003_AUT",
        "EPIC_004_BRK",
        "EPIC_005_CRD",
        "EPIC_006_PNL",
        "EPIC_007_WFT",
    ]
    for e in manifest["epics"]:
        proc = subprocess.run(
            [sys.executable, str(dest / "cns" / "epic.py"), "validate", "--strict", "--epic", e["epic_dir"]],
            cwd=str(dest),
            env=clean_subprocess_env(repo_root=dest),
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"{e['epic_id']} validate --strict failed:\n{proc.stdout}\n{proc.stderr}"


def test_bench_autopilot_deterministic(tmp_path: Path) -> None:
    """--bench autopilot runs Suites 1-5 independently at $0.00."""
    dest = tmp_path / "lab-autopilot"
    sc = run_lab.run_lab(output_dir=dest, bench="autopilot", mode="deterministic", with_bare_remote=True)
    assert sc["passed"] is True, json.dumps(sc, indent=2)
    assert sc["total_cost_usd"] == 0.0
    assert sc["suites_total"] == 5
    assert sc["suites_passed"] == 5
    assert [s["epic_id"] for s in sc["suites"]] == [
        "EPIC_001_ENG",
        "EPIC_002_RES",
        "EPIC_003_AUT",
        "EPIC_004_BRK",
        "EPIC_005_CRD",
    ]


def test_bench_orchestration_deterministic(tmp_path: Path) -> None:
    """--bench orchestration runs Suites 6-7 independently at $0.00."""
    dest = tmp_path / "lab-orchestration"
    sc = run_lab.run_lab(output_dir=dest, bench="orchestration", mode="deterministic")
    assert sc["passed"] is True, json.dumps(sc, indent=2)
    assert sc["total_cost_usd"] == 0.0
    assert sc["suites_total"] == 2
    assert sc["suites_passed"] == 2
    assert [s["epic_id"] for s in sc["suites"]] == ["EPIC_006_PNL", "EPIC_007_WFT"]


def test_bench_all_deterministic_under_60s_and_scorecard(tmp_path: Path) -> None:
    """--bench all --mode deterministic runs all 7 suites + cross-seam check in < 60s."""
    sc_json = tmp_path / "scorecard.json"
    sc_md = tmp_path / "scorecard.md"
    sc = run_lab.run_lab(
        bench="all",
        mode="deterministic",
        scorecard_json=sc_json,
        scorecard_md=sc_md,
    )
    assert sc["passed"] is True, json.dumps(sc, indent=2)
    assert sc["total_cost_usd"] == 0.0
    max_wall = 150.0 if (os.environ.get("CI") or os.environ.get("PYTEST_XDIST_WORKER")) else 60.0
    assert sc["total_wall_seconds"] < max_wall
    assert sc["suites_total"] == 8  # 7 suites + cross_seam_autopilot_orchestration
    assert sc["suites_passed"] == 8
    assert sc_json.is_file()
    assert sc_md.is_file()
    assert "EPIC_001_ENG" in sc_md.read_text(encoding="utf-8")
    assert "EPIC_007_WFT" in sc_md.read_text(encoding="utf-8")


def test_live_mode_enforces_hard_stopping_bounds(tmp_path: Path) -> None:
    """--mode live refuses to launch without budget/wave/timeout caps or > $10 without --allow-high-budget."""
    with pytest.raises(ValueError, match="budget-cap-usd"):
        run_lab.run_lab(bench="autopilot", mode="live", max_waves=1, timeout=60.0)

    with pytest.raises(ValueError, match="allow-high-budget"):
        run_lab.run_lab(bench="autopilot", mode="live", budget_cap_usd=15.0, max_waves=1, timeout=60.0)

    with pytest.raises(ValueError, match="max-waves"):
        run_lab.run_lab(bench="autopilot", mode="live", budget_cap_usd=1.0, timeout=60.0)

    with pytest.raises(ValueError, match="timeout"):
        run_lab.run_lab(bench="autopilot", mode="live", budget_cap_usd=1.0, max_waves=1)

    # CLI also exits non-zero cleanly when bounds are omitted
    proc = subprocess.run(
        [sys.executable, str(LAB_DIR / "run_lab.py"), "--mode", "live", "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    err_payload = json.loads(proc.stdout)
    assert err_payload["ok"] is False
    assert "budget-cap-usd" in err_payload["error"]
