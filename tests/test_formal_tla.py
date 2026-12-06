"""Structural and runner verification tests for EOS TLA+ models (`formal/tla/` + `scripts/run_tlc.py`)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TLA_DIR = ROOT / "formal" / "tla"
RUN_TLC = ROOT / "scripts" / "run_tlc.py"

sys.path.insert(0, str(ROOT / "scripts"))
import run_tlc  # noqa: E402


EXPECTED_MODELS: dict[str, dict[str, object]] = {
    "EOSClaimReorder": {
        "models": ["framework/epic.py", "framework/eos_control.py", "framework/eos_board.py"],
        "flag": "AllowBuggyRace",
        "invariants": [
            "NoDoubleClaim",
            "NoOverlappingActivePaths",
            "ClaimedCardImmutable",
            "PrecedenceRespected",
            "NoNestedLockDeadlock",
            "ClaimEpochFencing",
        ],
    },
    "EOSControlSync": {
        "models": ["framework/eos_board.py"],
        "flag": "AllowBuggyMerge",
        "invariants": [
            "PauseBeatsConcurrentResume",
            "PausedBlocksNewClaims",
            "SingleWinnerReservation",
            "NoCrossUserMessageTamper",
        ],
    },
}


def _extract_cfg_constants(cfg_text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in cfg_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("\\*"):
            continue
        m = re.match(r"^([A-Za-z0-9_]+)\s*=\s*(.+)$", stripped)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def _extract_cfg_invariants(cfg_text: str) -> list[str]:
    invs: list[str] = []
    for line in cfg_text.splitlines():
        stripped = line.strip()
        m = re.match(r"^INVARIANT\s+([A-Za-z0-9_]+)\b", stripped)
        if m:
            invs.append(m.group(1))
    return invs


def test_tla_specs_and_configs_exist_with_valid_headers() -> None:
    for mod_name, meta in EXPECTED_MODELS.items():
        tla_path = TLA_DIR / f"{mod_name}.tla"
        fixed_cfg = TLA_DIR / f"{mod_name}_Fixed.cfg"
        buggy_cfg = TLA_DIR / f"{mod_name}_Buggy.cfg"
        assert tla_path.is_file(), f"Missing {tla_path}"
        assert fixed_cfg.is_file(), f"Missing {fixed_cfg}"
        assert buggy_cfg.is_file(), f"Missing {buggy_cfg}"

        tla_text = tla_path.read_text(encoding="utf-8")
        assert f"---- MODULE {mod_name} ----" in tla_text
        assert "\n====" in tla_text
        assert "EXTENDS Naturals, Sequences, FiniteSets, TLC" in tla_text
        assert re.search(r"(?m)^Init\s*==", tla_text)
        assert re.search(r"(?m)^Next\s*==", tla_text)
        assert re.search(r"(?m)^Spec\s*==", tla_text)

        # Verify Models: header names exact existing repo files
        models_line = re.search(r"Models:\s*(.+)", tla_text)
        assert models_line is not None, f"Missing Models: header in {tla_path}"
        declared_paths = [
            tok.strip().rstrip(".,;:")
            for tok in models_line.group(1).split(",")
            if tok.strip()
        ]
        for expected_path in meta["models"]:  # type: ignore[attr-defined]
            assert expected_path in declared_paths, f"{expected_path} missing from Models: in {tla_path}"
        for rel_path in declared_paths:
            assert (ROOT / rel_path).is_file(), f"Models: references non-existent file {rel_path}"

        # Verify all required invariants are defined in .tla and listed in both .cfg files
        fixed_text = fixed_cfg.read_text(encoding="utf-8")
        buggy_text = buggy_cfg.read_text(encoding="utf-8")
        assert "SPECIFICATION Spec" in fixed_text
        assert "SPECIFICATION Spec" in buggy_text

        fixed_invs = _extract_cfg_invariants(fixed_text)
        buggy_invs = _extract_cfg_invariants(buggy_text)
        for inv in meta["invariants"]:  # type: ignore[attr-defined]
            assert re.search(rf"(?m)^{re.escape(inv)}\s*==", tla_text), f"Invariant {inv} not defined in {tla_path}"
            assert inv in fixed_invs, f"Invariant {inv} missing in {fixed_cfg}"
            assert inv in buggy_invs, f"Invariant {inv} missing in {buggy_cfg}"

        # Verify Fixed sets bug flag FALSE and Buggy sets it TRUE
        flag = str(meta["flag"])
        fixed_consts = _extract_cfg_constants(fixed_text)
        buggy_consts = _extract_cfg_constants(buggy_text)
        assert fixed_consts.get(flag) == "FALSE", f"{fixed_cfg} must set {flag} = FALSE"
        assert buggy_consts.get(flag) == "TRUE", f"{buggy_cfg} must set {flag} = TRUE"


def test_run_tlc_discover_and_list() -> None:
    configs = run_tlc.discover_configs(TLA_DIR)
    by_name = {c["config"].name: c["expected"] for c in configs}
    assert by_name == {
        "EOSClaimReorder_Buggy.cfg": "fail",
        "EOSClaimReorder_Fixed.cfg": "pass",
        "EOSControlSync_Buggy.cfg": "fail",
        "EOSControlSync_Fixed.cfg": "pass",
    }

    proc = subprocess.run(
        [sys.executable, str(RUN_TLC), "--list", "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert len(payload["configs"]) == 4


def test_run_tlc_missing_jar_graceful_and_required_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing_jar = tmp_path / "nonexistent_tla2tools.jar"
    monkeypatch.setenv("TLA2TOOLS_JAR", str(missing_jar))
    monkeypatch.setattr(run_tlc, "find_tla2tools_jar", lambda explicit_jar=None, repo_root=ROOT: None)

    # Without --require-tlc: graceful skip (exit 0)
    assert run_tlc.main(["--jar", str(missing_jar), "--json"]) == 0
    # With --require-tlc: strict failure (exit 2)
    assert run_tlc.main(["--jar", str(missing_jar), "--require-tlc", "--json"]) == 2


def test_run_tlc_cli_missing_jar_subprocess(tmp_path: Path) -> None:
    env = dict(os.environ)
    env["TLA2TOOLS_JAR"] = str(tmp_path / "absent.jar")
    proc_req = subprocess.run(
        [sys.executable, str(RUN_TLC), "--jar", str(tmp_path / "absent.jar"), "--require-tlc", "--json"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_req.returncode == 2
    payload = json.loads(proc_req.stdout)
    assert payload["ok"] is False
    assert "tla2tools.jar" in payload["error"] or "java" in payload["error"]


def test_run_single_config_pass_and_buggy_fail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_jar = tmp_path / "tla2tools.jar"
    fake_jar.write_bytes(b"")
    fixed_entry = {
        "config": TLA_DIR / "EOSClaimReorder_Fixed.cfg",
        "config_rel": "formal/tla/EOSClaimReorder_Fixed.cfg",
        "tla": TLA_DIR / "EOSClaimReorder.tla",
        "tla_rel": "formal/tla/EOSClaimReorder.tla",
        "module": "EOSClaimReorder",
        "expected": "pass",
    }
    buggy_entry = {
        "config": TLA_DIR / "EOSClaimReorder_Buggy.cfg",
        "config_rel": "formal/tla/EOSClaimReorder_Buggy.cfg",
        "tla": TLA_DIR / "EOSClaimReorder.tla",
        "tla_rel": "formal/tla/EOSClaimReorder.tla",
        "module": "EOSClaimReorder",
        "expected": "fail",
    }

    def _mock_run_pass(cmd, **_kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout="Model checking completed. No error has been found.\n1234 states generated, 512 distinct states found, 0 states left on queue.",
            stderr="",
        )

    def _mock_run_violation(cmd, **_kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(
            cmd,
            12,
            stdout="Error: Invariant ClaimEpochFencing is violated.\n42 states generated, 18 distinct states found",
            stderr="",
        )

    monkeypatch.setattr(run_tlc.subprocess, "run", _mock_run_pass)
    res_fixed_ok = run_tlc.run_single_config(fixed_entry, java_bin="java", jar_path=fake_jar)
    assert res_fixed_ok["ok"] is True
    assert res_fixed_ok["distinct_states"] == 512

    res_buggy_unexpected_pass = run_tlc.run_single_config(buggy_entry, java_bin="java", jar_path=fake_jar)
    assert res_buggy_unexpected_pass["ok"] is False

    monkeypatch.setattr(run_tlc.subprocess, "run", _mock_run_violation)
    res_buggy_caught = run_tlc.run_single_config(buggy_entry, java_bin="java", jar_path=fake_jar)
    assert res_buggy_caught["ok"] is True
    assert res_buggy_caught["violated_invariant"] == "ClaimEpochFencing"

    res_fixed_failed = run_tlc.run_single_config(fixed_entry, java_bin="java", jar_path=fake_jar)
    assert res_fixed_failed["ok"] is False

