"""Regression tests for S1-05: diff-level test-weakening heuristic in check-pr and PR Proof Packet."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_proof  # noqa: E402
import epic as epic_mod  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    import subprocess

    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo_with_tests(tmp_path: Path, name: str = "tw_repo") -> tuple[Path, Path, str]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".cns-local/\n.eos-local/\n.cns-board/\n.eos-board/\n__pycache__/\n", encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_calc.py").write_text(
        "def test_add_positive():\n"
        "    assert 1 + 2 == 3\n"
        "    assert 10 >= 5\n"
        "    assert 0.001 < 0.01\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_legacy.py").write_text(
        "def test_legacy():\n    assert True\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_TWK"
    epic_mod.init_epic(ep_dir, "EPIC_001_TWK", "Test Weakening Epic", light=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init repo")
    base_sha = _git(repo, "rev-parse", "HEAD")
    return repo, ep_dir, base_sha


def _create_verified_card(repo: Path, ep_dir: Path, owns_paths: list[str]) -> None:
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-05",
        "Check test weakening",
        "S1",
        status="todo",
        owns_paths=owns_paths,
        acceptance="- [x] Verified",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, "S1-05", agent="claude-dev")
    epic_mod.run_card_verification(ep, "S1-05", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
    epic_mod.release_card(
        ep,
        "S1-05",
        status="done",
        agent="claude-dev",
        note="Done",
        skeptic_by="gemini-rev",
        auditor_model_family="gemini",
    )


def test_deleted_test_file_and_added_skip_markers_flagged_and_opt_in_strict(tmp_path: Path) -> None:
    repo, ep_dir, base_sha = _init_repo_with_tests(tmp_path, "tw_del_skip")

    # Delete tests/test_legacy.py and add pytest.mark.skip + xfail in tests/test_calc.py
    (repo / "tests" / "test_legacy.py").unlink()
    (repo / "tests" / "test_calc.py").write_text(
        "import pytest\n\n"
        "@pytest.mark.skip(reason='flaky')\n"
        "def test_add_positive():\n"
        "    assert 1 + 2 == 3\n"
        "    assert 10 >= 5\n"
        "    assert 0.001 < 0.01\n\n"
        "@pytest.mark.xfail\n"
        "def test_new_xfail():\n"
        "    assert True\n",
        encoding="utf-8",
    )
    _create_verified_card(repo, ep_dir, ["tests/test_calc.py", "tests/test_legacy.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "weaken tests")

    # Default mode: warning (passed=True, merge_confidence=MEDIUM, exact paths in markdown & JSON)
    res_warn = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-05"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res_warn["passed"] is True
    assert res_warn["exit_code"] == 0
    tw = res_warn["test_weakening"]
    assert tw["detected"] is True
    assert tw["strict_fail"] is False
    assert "tests/test_legacy.py" in tw["deleted_test_files"]
    assert "tests/test_calc.py" in tw["files"]
    assert "tests/test_legacy.py" in tw["files"]
    assert len(tw["added_skip_markers"]) >= 2
    assert res_warn["merge_confidence"]["level"] == "MEDIUM"
    assert "Test-Weakening Heuristic" in res_warn["markdown"]
    assert "tests/test_legacy.py" in res_warn["markdown"]
    assert "tests/test_calc.py" in res_warn["markdown"]

    # Opt-in strict hard-fail: passed=False, exit_code=1, overall_status=fail_test_weakening, LOW confidence
    res_fail = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-05"],
        base=base_sha,
        head="HEAD",
        strict=True,
        strict_test_weakening=True,
    )
    assert res_fail["passed"] is False
    assert res_fail["exit_code"] == 1
    assert res_fail["overall_status"] == "fail_test_weakening"
    assert res_fail["test_weakening"]["strict_fail"] is True
    assert res_fail["merge_confidence"]["level"] == "LOW"
    assert any(
        a["path"] == "tests/test_legacy.py" and a["annotation_level"] == "failure"
        for a in res_fail["check_run"]["output"]["annotations"]
    )


def test_net_dropped_assertions_and_loosened_thresholds_detected_without_false_positives(tmp_path: Path) -> None:
    repo, ep_dir, base_sha = _init_repo_with_tests(tmp_path, "tw_assert_thresh")

    # Drop 2 assertions and loosen numeric threshold (< 0.01 -> < 0.5)
    (repo / "tests" / "test_calc.py").write_text(
        "def test_add_positive():\n"
        "    assert 0.001 < 0.5\n",
        encoding="utf-8",
    )
    _create_verified_card(repo, ep_dir, ["tests/test_calc.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "drop assertions and loosen threshold")

    res = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-05"],
        base=base_sha,
        head="HEAD",
        strict=True,
        strict_test_weakening=True,
    )
    assert res["passed"] is False
    assert res["exit_code"] == 1
    tw = res["test_weakening"]
    assert tw["detected"] is True
    assert any(item["path"] == "tests/test_calc.py" and item["net_dropped"] == 2 for item in tw["net_dropped_assertions"])
    assert any(item["path"] == "tests/test_calc.py" and item["old"] == "0.01" and item["new"] == "0.5" for item in tw["loosened_thresholds"])

    # Clean strengthening edit (adding assertions + tightening threshold) must NOT false-positive
    repo_ok, ep_ok, base_ok = _init_repo_with_tests(tmp_path, "tw_strengthen")
    (repo_ok / "tests" / "test_calc.py").write_text(
        "def test_add_positive():\n"
        "    assert 1 + 2 == 3\n"
        "    assert 10 >= 8\n"
        "    assert 0.001 < 0.005\n"
        "    assert 2 + 2 == 4\n",
        encoding="utf-8",
    )
    _create_verified_card(repo_ok, ep_ok, ["tests/test_calc.py"])
    _git(repo_ok, "add", "-A")
    _git(repo_ok, "commit", "-qm", "strengthen tests")

    res_ok = cns_proof.run_pr_proof_check(
        repo_ok,
        epic_path=ep_ok,
        card_ids=["S1-05"],
        base=base_ok,
        head="HEAD",
        strict=True,
        strict_test_weakening=True,
    )
    assert res_ok["passed"] is True
    assert res_ok["exit_code"] == 0
    assert res_ok["test_weakening"]["detected"] is False
    assert res_ok["merge_confidence"]["level"] in ("HIGH", "MEDIUM")
    assert not any("weakening" in r.lower() for r in res_ok["merge_confidence"]["reasons"])


def test_patch_level_js_spec_markers_and_timeout_loosening(tmp_path: Path) -> None:
    patch = (
        "diff --git a/ui/app.spec.ts b/ui/app.spec.ts\n"
        "--- a/ui/app.spec.ts\n"
        "+++ b/ui/app.spec.ts\n"
        "@@ -1,3 +1,3 @@\n"
        "-it('renders fast', () => {\n"
        "-  expect(elapsed).toBeLessThan(10);\n"
        "-}, { timeout: 100 });\n"
        "+it.skip('renders fast', () => {\n"
        "+  expect(elapsed).toBeLessThan(10);\n"
        "+}, { timeout: 5000 });\n"
    )
    tw = cns_proof.analyze_test_weakening_diff(tmp_path, diff_patch_text=patch, strict=False)
    assert tw["detected"] is True
    assert tw["files"] == ["ui/app.spec.ts"]
    assert any(m["marker"] == "js_ts_skip" for m in tw["added_skip_markers"])
    assert any(t["old"] == "100" and t["new"] == "5000" for t in tw["loosened_thresholds"])
