"""Tests for EPIC_042_SWX/S1-04: reads_paths contracts, post-merge re-verify, and opt-in stale --rerun."""

from __future__ import annotations

import itertools
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import cns_proof
import epic as epic_mod
import streams


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(root), check=True, capture_output=True)


def test_evaluate_stale_rerun_gate_exhaustive_256_states() -> None:
    seen_decisions: set[str] = set()
    for bits in itertools.product((False, True), repeat=8):
        (
            rerun_opted_in,
            is_cli_human_surface,
            card_is_stale,
            repo_and_receipt_trusted,
            argv_allowlisted,
            within_budget_and_timeout,
            command_exited_zero,
            holdout_gate_ok,
        ) = bits
        res = cns_proof.evaluate_stale_rerun_gate(*bits)
        seen_decisions.add(res["decision"])
        if not rerun_opted_in:
            assert res["decision"] == "noop_rerun_disabled" and not res["allow_repin"]
        elif not is_cli_human_surface:
            assert res["decision"] == "deny_non_cli_surface" and not res["allow_repin"]
        elif not card_is_stale:
            assert res["decision"] == "noop_already_fresh" and not res["allow_repin"]
        elif not repo_and_receipt_trusted:
            assert res["decision"] == "deny_untrusted_or_tampered_receipt" and not res["allow_repin"]
        elif not argv_allowlisted:
            assert res["decision"] == "deny_disallowed_command" and not res["allow_repin"]
        elif not within_budget_and_timeout:
            assert res["decision"] == "deny_budget_or_timeout_exceeded" and not res["allow_repin"]
        elif command_exited_zero and holdout_gate_ok:
            assert res["decision"] == "allow_repin_receipt" and res["allow_repin"] is True
        else:
            assert res["decision"] == "deny_rerun_failed_no_repin" and not res["allow_repin"]

    assert seen_decisions == {
        "noop_rerun_disabled",
        "deny_non_cli_surface",
        "noop_already_fresh",
        "deny_untrusted_or_tampered_receipt",
        "deny_disallowed_command",
        "deny_budget_or_timeout_exceeded",
        "allow_repin_receipt",
        "deny_rerun_failed_no_repin",
    }


def test_stale_rerun_argv_allowlist_fail_closed() -> None:
    # Safe runners allowed
    for safe_argv in (
        ["pytest", "-q", "tests/test_sample.py"],
        ["python3", "-m", "pytest", "-q"],
        ["/usr/bin/python3", "-m", "unittest"],
        ["python3", "scripts/check_cns_invariants.py"],
        ["cargo", "test"],
        ["go", "test", "./..."],
        ["lake", "build"],
        ["npm", "test"],
    ):
        ok, reason = cns_proof.is_stale_rerun_argv_allowlisted(safe_argv)
        assert ok is True, f"expected allowed: {safe_argv} ({reason})"

    # Dangerous / shell / inline / untrusted commands denied
    for bad_argv in (
        [],
        ["bash", "-c", "echo pwn"],
        ["sh", "-c", "rm -rf /"],
        ["python3", "-c", "import os; os.system('id')"],
        ["python3", "evil_script.py"],
        ["python3", "../scripts/check_foo.py"],
        ["curl", "https://example.com"],
        ["env", "pytest"],
        ["sudo", "pytest"],
        ["docker", "run", "alpine"],
        ["-m", "pytest"],
        ["npm", "run", "deploy"],
    ):
        ok, _ = cns_proof.is_stale_rerun_argv_allowlisted(bad_argv)
        assert ok is False, f"expected denied: {bad_argv}"


def test_reads_paths_stamping_drift_detection_and_opt_in_rerun(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "owned.py").write_text("VALUE = 1\n", encoding="utf-8")
    (tmp_path / "src" / "contract.py").write_text("SCHEMA_V = 1\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text(
        "def test_pass():\n    assert True\n", encoding="utf-8"
    )
    ep_dir = tmp_path / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Reads Paths Test", light=True)
    ep = epic_mod.load_epic(ep_dir, repo_root=tmp_path)
    card_path = ep.work / "S1-01.md"
    card_path.write_text(
        """---
id: S1-01
title: "Verify reads_paths drift"
stage: S1
status: in_progress
owner: worker-1
owns_paths: ["src/owned.py"]
reads_paths: ["src/contract.py"]
depends_on: []
decisions: []
spec: []
evidence: []
created: "2026-12-16"
updated: "2026-12-16"
---

# S1-01 — Verify reads_paths drift

## Scope
Test reads_paths invalidation.

## Acceptance
Passing receipt stamps Reads Files SHA-256.

## History
- 2026-12-16 — created.
""",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=str(tmp_path), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(tmp_path), check=True, capture_output=True)

    # Verify card — receipt must stamp Reads Files SHA-256
    vres = epic_mod.run_card_verification(
        ep,
        "S1-01",
        [sys.executable, "-m", "pytest", "-q", "tests/test_ok.py"],
        agent="worker-1",
    )
    assert vres["exit_code"] == 0
    rec_path = ep.root / "evidence" / "verify-S1-01.log"
    rec_txt = rec_path.read_text(encoding="utf-8")
    assert "Reads Files SHA-256: sha256:" in rec_txt

    # Mark card done and commit receipt
    epic_mod.release_card(ep, "S1-01", agent="worker-1", status="done", note="verified")
    subprocess.run(["git", "add", "."], cwd=str(tmp_path), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "verified"], cwd=str(tmp_path), check=True, capture_output=True)

    # Initially fresh
    stale_before = streams.scan_repo_stale_evidence(tmp_path, strict=True, epic_mod=epic_mod)
    assert stale_before == []

    # Mutate ONLY reads_paths contract file (owns_paths untouched!)
    (tmp_path / "src" / "contract.py").write_text("SCHEMA_V = 2\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/contract.py"], cwd=str(tmp_path), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "bump contract"], cwd=str(tmp_path), check=True, capture_output=True)

    stale_after = streams.scan_repo_stale_evidence(
        tmp_path,
        strict=True,
        require_git_head_fresh=True,
        epic_mod=epic_mod,
    )
    assert len(stale_after) == 1
    assert stale_after[0]["uid"] == "EPIC_001_TST/S1-01"
    assert any("reads_paths" in r for r in stale_after[0]["reasons"])

    # Opt-in stale --rerun re-runs allowlisted pytest and re-pins receipt
    rerun_res = epic_mod.rerun_stale_verifications(
        tmp_path,
        stale_after,
        max_commands=5,
        timeout_seconds=60,
        budget_seconds=120,
    )
    assert rerun_res["ok"] is True
    assert rerun_res["repinned"] == 1
    assert rerun_res["commands_run"] == 1

    # Fresh again after re-pinning!
    stale_final = streams.scan_repo_stale_evidence(
        tmp_path,
        strict=True,
        require_git_head_fresh=True,
        epic_mod=epic_mod,
    )
    assert stale_final == []

    # Regression: failed stale --rerun must NOT clobber pinned receipt or card history on disk
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert False\n", encoding="utf-8")
    (tmp_path / "src" / "contract.py").write_text("SCHEMA_V = 3\n", encoding="utf-8")
    subprocess.run(["git", "add", "tests/test_ok.py", "src/contract.py"], cwd=str(tmp_path), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "break test"], cwd=str(tmp_path), check=True, capture_output=True)

    prior_receipt_bytes = rec_path.read_bytes()
    prior_card_text = (ep.work / "S1-01.md").read_text(encoding="utf-8")
    stale_broken = streams.scan_repo_stale_evidence(
        tmp_path, strict=True, require_git_head_fresh=True, epic_mod=epic_mod
    )
    fail_res = epic_mod.rerun_stale_verifications(
        tmp_path, stale_broken, max_commands=5, timeout_seconds=60, budget_seconds=120
    )
    assert fail_res["ok"] is False
    assert fail_res["repinned"] == 0
    assert fail_res["failed"] == 1
    assert rec_path.read_bytes() == prior_receipt_bytes
    assert (ep.work / "S1-01.md").read_text(encoding="utf-8") == prior_card_text

