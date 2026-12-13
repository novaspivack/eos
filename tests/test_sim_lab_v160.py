"""Tests for EOS v1.6.0 Wheel-Packaged $0 Real-Process Sim-Lab (S2-04)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_sim  # noqa: E402


EXPECTED_SCENARIO_IDS = [
    "claim_contention",
    "rewind_negative_memory",
    "board_pause_and_budget",
    "pr_proof_scope_creep",
    "recall_triggers_and_bakeoff",
    "autopilot_safety_cycle",
]


def test_run_sim_lab_all_five_scenarios_pass_and_cleanup() -> None:
    tmp_base = Path(tempfile.gettempdir()).resolve()
    before_dirs = {
        p.name for p in tmp_base.glob("eos-sim-lab-*") if p.is_dir()
    }

    res = cns_sim.run_sim_lab(python_executable=sys.executable)

    after_dirs = {
        p.name for p in tmp_base.glob("eos-sim-lab-*") if p.is_dir()
    }
    assert after_dirs - before_dirs == set()

    assert res["all_passed"] is True, res
    assert res["passed_count"] == 6
    assert res["total_count"] == 6
    assert res["token_cost_usd"] == 0.0
    assert res["elapsed_seconds"] < 30.0  # generous upper bound for slow CI VMs
    assert [sc["id"] for sc in res["scenarios"]] == EXPECTED_SCENARIO_IDS
    for sc in res["scenarios"]:
        assert sc["passed"] is True, sc
        assert isinstance(sc["detail"], str) and sc["detail"].strip()
        assert sc["elapsed_seconds"] >= 0.0

    report = cns_sim.format_sim_lab_report(res)
    assert "PASS (6/6 scenarios" in report
    for sid in EXPECTED_SCENARIO_IDS:
        assert f"`{sid}`" in report


def test_emit_sim_template_and_security_guards(tmp_path: Path) -> None:
    tpl_dir = tmp_path / "sim-tpl"
    out = cns_sim.emit_sim_template(tpl_dir)
    assert out["ok"] is True
    assert (tpl_dir / "README.md").is_file()
    assert (tpl_dir / "run_sim.py").is_file()

    # Running emitted template in subprocess succeeds cleanly
    proc = subprocess.run(
        [sys.executable, str(tpl_dir / "run_sim.py"), "--json"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["all_passed"] is True
    assert payload["passed_count"] == 6

    # Refuses to clobber existing non-empty files
    with pytest.raises(cns_sim.SimLabError, match="clobber"):
        cns_sim.emit_sim_template(tpl_dir)

    # Refuses '..' traversal
    with pytest.raises(cns_sim.SimLabError, match="traversal"):
        cns_sim.emit_sim_template(tmp_path / "a" / ".." / "b")

    # Refuses symlinked destination
    real_target = tmp_path / "real_dir"
    real_target.mkdir()
    sym_dir = tmp_path / "sym_dir"
    os.symlink(real_target, sym_dir)
    with pytest.raises(cns_sim.SimLabError, match="symlink"):
        cns_sim.emit_sim_template(sym_dir)


def test_scripts_eos_bench_sim_cli_json_and_emit(tmp_path: Path) -> None:
    bench_script = REPO_ROOT / "scripts" / "cns_bench_sim.py"
    proc = subprocess.run(
        [sys.executable, str(bench_script), "--json"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["all_passed"] is True
    assert payload["passed_count"] == 6
    assert payload["token_cost_usd"] == 0.0

    # Also verify --emit-template CLI mode
    cli_tpl = tmp_path / "cli-tpl"
    proc_emit = subprocess.run(
        [sys.executable, str(bench_script), "--emit-template", str(cli_tpl), "--json"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc_emit.returncode == 0, proc_emit.stderr
    emit_payload = json.loads(proc_emit.stdout)
    assert emit_payload["ok"] is True
    assert (cli_tpl / "run_sim.py").is_file()


def test_examples_sim_lab_runner_cli() -> None:
    runner = REPO_ROOT / "examples" / "sim-lab" / "run_sim.py"
    proc = subprocess.run(
        [sys.executable, str(runner), "--json"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["all_passed"] is True
    assert payload["passed_count"] == 6


def test_wheel_layout_eos_sim_works_without_repo_checkout(tmp_path: Path) -> None:
    import shutil

    site_dir = tmp_path / "site"
    pkg_dir = site_dir / "swarmcns_pkg"
    pkg_dir.mkdir(parents=True)
    shutil.copy2(REPO_ROOT / "swarmcns_pkg" / "__init__.py", pkg_dir / "__init__.py")
    shutil.copytree(
        REPO_ROOT / "framework",
        pkg_dir / "_framework",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )

    isolated_cwd = tmp_path / "consumer_repo"
    isolated_cwd.mkdir()

    # Copy portable template and run it outside the EOS repo checkout
    env = dict(os.environ)
    inherited = [p for p in sys.path if p]
    env["PYTHONPATH"] = os.pathsep.join([str(site_dir), *inherited])
    tpl_dir = isolated_cwd / "ci-sim"
    cns_sim.emit_sim_template(tpl_dir)

    proc = subprocess.run(
        [sys.executable, str(tpl_dir / "run_sim.py"), "--json"],
        cwd=str(isolated_cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["all_passed"] is True
    assert payload["passed_count"] == 6
    assert payload["token_cost_usd"] == 0.0
