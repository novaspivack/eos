"""Tests for EOS v1.8.0 S1-04: PR Proof 1-line Merge Confidence and check_receipt_head_freshness()."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_proof  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _init_git_epic_repo(tmp_path: Path, name: str = "conf_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".cns-local/\n.cns-board/\n.cns-site/\n**/.cns.lock\n"
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"])
    ep_dir = repo / "specs" / "EPIC_001_CNF"
    epic_mod.init_epic(ep_dir, "EPIC_001_CNF", "Confidence Test Epic", light=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v1'\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    return repo, ep_dir


def _make_verified_card(
    repo: Path,
    ep_dir: Path,
    card_id: str = "S1-01",
    *,
    owns_paths: list[str] | None = None,
    agent: str = "claude-coder",
    skeptic_by: str = "gemini-verifier",
    writer_model_family: str = "claude",
    auditor_model_family: str = "gemini",
) -> Path:
    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(
        ep,
        card_id,
        f"Implement {card_id}",
        "S1",
        status="todo",
        owns_paths=owns_paths if owns_paths is not None else ["src/app.py"],
        acceptance="- [x] Tests pass",
        extra_meta={
            "writer_model_family": writer_model_family,
            "auditor_model_family": auditor_model_family,
        },
    )
    epic_mod.claim_card(ep, card_id, agent=agent)
    epic_mod.run_card_verification(ep, card_id, [sys.executable, "-c", "print('ok')"], agent=agent)
    epic_mod.release_card(
        ep,
        card_id,
        status="done",
        agent=agent,
        note="Verified and done",
        skeptic_by=skeptic_by,
        auditor_model_family=auditor_model_family,
        skip_cross_model=(writer_model_family == auditor_model_family),
    )
    return cpath


def _base_clean_report() -> dict[str, Any]:
    return {
        "verdict": "pass_verified",
        "overall_status": "pass_verified",
        "passed": True,
        "require_cross_model": True,
        "require_signed_commits": False,
        "signed_commits": {"enabled": False, "ok": True, "checked": 0, "failed": []},
        "diff_unavailable": False,
        "persona_violation": False,
        "cards": [
            {
                "id": "S1-01",
                "status": "done",
                "complete": True,
                "receipts_valid": True,
                "head_drifted": False,
                "receipt_mutated_in_pr": False,
                "verify_receipts": [
                    {"valid": True, "hash_matches": True, "head_drifted": False, "holdout_gate": "PASS"}
                ],
            }
        ],
        "blast_radius": {
            "total_files": 2,
            "total_lines": 40,
            "in_scope": ["src/app.py", "tests/test_app.py"],
            "protected_escapes": [],
            "allowed_unowned": [],
            "unowned_non_protected": [],
            "protected_outside_owns": False,
            "non_protected_creep": False,
            "holdout_modified": [],
        },
        "receipts": {"total": 1, "valid": 1, "invalid": 0, "drifted": 0, "mutated_in_pr": 0},
        "cross_model": {"required": True, "distinct": True, "same_model_self_audit": False},
    }


# ---------------------------------------------------------------------------
# 1. compute_merge_confidence() Deterministic Rules
# ---------------------------------------------------------------------------


def test_compute_merge_confidence_high_and_blast_radius_boundaries() -> None:
    rep = _base_clean_report()
    mc = cns_proof.compute_merge_confidence(rep)
    assert mc["level"] == "HIGH"
    assert mc["primary_blocker"] is None
    assert mc["summary_line"] == "Merge Confidence: HIGH — all receipts fresh, clean blast radius, zero blockers."
    assert len(mc["reasons"]) >= 3

    # Exact threshold boundary (20 files, 1000 lines) remains HIGH
    rep_edge = _base_clean_report()
    rep_edge["blast_radius"]["total_files"] = 20
    rep_edge["blast_radius"]["total_lines"] = 1000
    assert cns_proof.compute_merge_confidence(rep_edge)["level"] == "HIGH"

    # Minimal synthetic passing report without optional fields also returns HIGH
    assert cns_proof.compute_merge_confidence({"verdict": "pass_verified", "passed": True})["level"] == "HIGH"


@pytest.mark.parametrize(
    ("mutator", "expected_substr"),
    [
        (lambda r: r.update({"verdict": "fail_no_linked_cards", "passed": False}), "no linked"),
        (lambda r: r.update({"verdict": "fail_scope_creep", "passed": False}), "strict_scope"),
        (lambda r: r.update({"verdict": "fail_incomplete_cards", "passed": False}), "incomplete"),
        (lambda r: r["blast_radius"].update({"protected_outside_owns": True, "protected_escapes": [".env"]}), "protected path"),
        (lambda r: r["blast_radius"].update({"holdout_modified": ["tests/holdout/h.py"]}), "holdout"),
        (lambda r: r["cards"][0]["verify_receipts"][0].update({"holdout_gate": "FAIL", "valid": False}), "holdout"),
        (lambda r: r["receipts"].update({"invalid": 1}), "receipt"),
        (lambda r: r["cards"][0]["verify_receipts"][0].update({"hash_matches": False, "valid": False}), "SHA-256"),
        (lambda r: r["receipts"].update({"drifted": 1}), "HEAD drift"),
        (lambda r: r["cards"][0].update({"head_drifted": True}), "HEAD drift"),
        (lambda r: r.update({"require_signed_commits": True, "signed_commits": {"enabled": True, "ok": False, "failed": [{"rev": "abc"}]}}), "unsigned"),
        (lambda r: r.update({"verdict": "fail_cross_model_signoff", "passed": False, "cross_model": {"required": True, "distinct": False}}), "cross-model"),
        (lambda r: r.update({"diff_unavailable": True, "is_shallow_clone": True, "passed": False}), "shallow clone"),
        (lambda r: r.update({"persona_violation": True, "overall_status": "fail_persona_violation", "passed": False}), "persona"),
    ],
)
def test_compute_merge_confidence_low_blockers(mutator: Any, expected_substr: str) -> None:
    rep = _base_clean_report()
    mutator(rep)
    mc = cns_proof.compute_merge_confidence(rep)
    assert mc["level"] == "LOW"
    assert isinstance(mc["primary_blocker"], str) and len(mc["primary_blocker"]) > 0
    assert mc["summary_line"].startswith("Merge Confidence: LOW — ")
    assert "\n" not in mc["summary_line"]
    assert expected_substr.lower() in mc["summary_line"].lower() or expected_substr.lower() in " ".join(mc["reasons"]).lower()


@pytest.mark.parametrize(
    ("mutator", "expected_substr"),
    [
        (lambda r: r["receipts"].update({"mutated_in_pr": 1}), "mutated in PR"),
        (lambda r: r["cards"][0].update({"receipt_mutated_in_pr": True}), "mutated in PR"),
        (lambda r: (r.update({"verdict": "pass_with_scope_warning"}), r["blast_radius"].update({"non_protected_creep": True, "unowned_non_protected": ["extra.py"]})), "unowned"),
        (lambda r: r["blast_radius"].update({"total_files": 21}), "21 files"),
        (lambda r: r["blast_radius"].update({"total_lines": 1001}), "1001 lines"),
        (lambda r: r["blast_radius"].update({"total_lines": None, "lines_added": 700, "lines_deleted": 350}), "1050 lines"),
        (lambda r: (r.update({"require_cross_model": False}), r["cross_model"].update({"required": False, "distinct": False, "same_model_self_audit": True})), "single-model"),
    ],
)
def test_compute_merge_confidence_medium_warnings(mutator: Any, expected_substr: str) -> None:
    rep = _base_clean_report()
    mutator(rep)
    mc = cns_proof.compute_merge_confidence(rep)
    assert mc["level"] == "MEDIUM"
    assert mc["primary_blocker"] is None
    assert mc["summary_line"].startswith("Merge Confidence: MEDIUM — ")
    assert "\n" not in mc["summary_line"]
    assert expected_substr.lower() in mc["summary_line"].lower()


def test_low_overrides_medium_warnings_and_renders_in_pr_proof_outputs(tmp_path: Path) -> None:
    # Combined LOW + MEDIUM produces LOW
    rep = _base_clean_report()
    rep["blast_radius"]["total_files"] = 35
    rep["receipts"]["mutated_in_pr"] = 1
    rep["blast_radius"]["protected_escapes"] = [".github/workflows/ci.yml"]
    rep["blast_radius"]["protected_outside_owns"] = True
    rep["verdict"] = "fail_protected_scope_creep"
    rep["passed"] = False
    mc = cns_proof.compute_merge_confidence(rep)
    assert mc["level"] == "LOW"
    assert "protected" in (mc["primary_blocker"] or "").lower()
    assert any("35 files" in reason for reason in mc["reasons"])

    # End-to-end run_pr_proof_check attaches merge_confidence to JSON, markdown, and check_run
    repo, ep_dir = _init_git_epic_repo(tmp_path, "e2e_mc")
    _make_verified_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])
    res_high = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert res_high["merge_confidence"]["level"] == "HIGH"
    assert res_high["markdown"].startswith("<!-- eos-pr-summary -->")
    assert res_high["merge_confidence"]["summary_line"] in res_high["markdown"]
    assert "Merge Confidence: HIGH" in res_high["check_run"]["output"]["summary"]
    assert json.loads(json.dumps(res_high))["merge_confidence"]["level"] == "HIGH"

    # Git diff > 1000 lines triggers MEDIUM automatically in run_pr_proof_check
    repo_big, ep_big = _init_git_epic_repo(tmp_path, "e2e_mc_big")
    base_sha = _git(repo_big, "rev-parse", "HEAD").stdout.strip()
    big_body = "\n".join(f"x_{i} = {i}" for i in range(1005)) + "\n"
    (repo_big / "src" / "app.py").write_text(big_body, encoding="utf-8")
    _make_verified_card(repo_big, ep_big, "S1-01", owns_paths=["src/app.py"])
    _git(repo_big, "add", "-A")
    _git(repo_big, "commit", "-qm", "large diff verified")
    res_big = cns_proof.run_pr_proof_check(
        repo_big,
        epic_path=ep_big,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res_big["passed"] is True
    assert res_big["blast_radius"]["total_lines"] > 1000
    assert res_big["merge_confidence"]["level"] == "MEDIUM"
    assert "lines > 1000" in res_big["merge_confidence"]["summary_line"]


# ---------------------------------------------------------------------------
# 2. Public check_receipt_head_freshness() Helper
# ---------------------------------------------------------------------------


def test_check_receipt_head_freshness_clean_and_one_commit_flow(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "fresh_ok")
    pre_head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    cpath = _make_verified_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "commit verified card")
    post_head = _git(repo, "rev-parse", "HEAD").stdout.strip()

    res = cns_proof.check_receipt_head_freshness(repo, cpath, require_cross_model=True)
    assert res["ok"] is True
    assert res["tree_clean"] is True
    assert res["receipt_sha_valid"] is True
    assert res["head_matches"] is True
    assert res["cross_model_ok"] is True
    assert res["receipt_git_head"] == pre_head
    assert res["current_head"] == post_head
    assert res["reasons"] == []

    # 1-commit PR flow: edit code -> verify -> release -> single commit -> check
    ep = epic_mod.load_epic(ep_dir)
    cpath2 = epic_mod.new_card(
        ep,
        "S1-02",
        "One commit flow",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified",
        extra_meta={"writer_model_family": "claude"},
    )
    epic_mod.claim_card(ep, "S1-02", agent="claude-coder")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-02", [sys.executable, "-c", "print('ok')"], agent="claude-coder")
    epic_mod.release_card(
        ep,
        "S1-02",
        status="done",
        agent="claude-coder",
        note="Released before commit",
        skeptic_by="gemini-verifier",
        auditor_model_family="gemini",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "one-commit verified S1-02")

    res_1c = cns_proof.check_receipt_head_freshness(repo, cpath2, require_cross_model=True)
    assert res_1c["ok"] is True
    assert res_1c["tree_clean"] is True
    assert res_1c["receipt_sha_valid"] is True
    assert res_1c["head_matches"] is True
    assert res_1c["cross_model_ok"] is True


def test_check_receipt_head_freshness_detects_dirty_tamper_drift_and_cross_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "fresh_fail")
    cpath = _make_verified_card(
        repo,
        ep_dir,
        "S1-01",
        owns_paths=["src/app.py"],
        agent="claude-dev",
        skeptic_by="claude-review",
        writer_model_family="claude",
        auditor_model_family="claude",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "commit same-model card")

    # 1. Same-model passes when cross-model not required, fails when required or locked by master policy
    res_sm_ok = cns_proof.check_receipt_head_freshness(repo, cpath, require_cross_model=False)
    assert res_sm_ok["ok"] is True
    assert res_sm_ok["cross_model_ok"] is True

    res_sm_fail = cns_proof.check_receipt_head_freshness(repo, cpath, require_cross_model=True)
    assert res_sm_fail["ok"] is False
    assert res_sm_fail["cross_model_ok"] is False
    assert any("cross-model" in r.lower() for r in res_sm_fail["reasons"])

    res_mp_inline = cns_proof.check_receipt_head_freshness(
        repo,
        cpath,
        require_cross_model=False,
        master_policy={"skeptic": {"require_different_model_family": True}},
    )
    assert res_mp_inline["ok"] is False
    assert res_mp_inline["cross_model_ok"] is False

    mp_file = tmp_path / "master_policy.yaml"
    mp_file.write_text("skeptic:\n  require_different_model_family: true\n", encoding="utf-8")
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(mp_file))
    res_mp_file = cns_proof.check_receipt_head_freshness(repo, cpath, require_cross_model=False)
    assert res_mp_file["ok"] is False
    assert res_mp_file["cross_model_ok"] is False
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(tmp_path / "none_mp.yaml"))

    # 2. Dirty working tree detected (but .cns.lock alone is ignored)
    (ep_dir / "_cns" / ".cns.lock").write_text("", encoding="utf-8")
    assert cns_proof.check_receipt_head_freshness(repo, cpath)["tree_clean"] is True
    (repo / "src" / "app.py").write_text("def hello():\n    return 'dirty'\n", encoding="utf-8")
    res_dirty = cns_proof.check_receipt_head_freshness(repo, cpath)
    assert res_dirty["ok"] is False
    assert res_dirty["tree_clean"] is False
    assert any("dirty" in r.lower() for r in res_dirty["reasons"])

    # 3. Post-verify commit on owns_paths -> HEAD drift
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "post-verify drift edit")
    res_drift = cns_proof.check_receipt_head_freshness(repo, cpath)
    assert res_drift["ok"] is False
    assert res_drift["tree_clean"] is True
    assert res_drift["receipt_sha_valid"] is True
    assert res_drift["head_matches"] is False
    assert res_drift["receipt_git_head"] != res_drift["current_head"]

    # 4. Tampered receipt -> SHA-256 mismatch
    rec_path = ep_dir / "evidence" / "verify-S1-01.log"
    rec_path.write_text(rec_path.read_text(encoding="utf-8") + "\ntampered\n", encoding="utf-8")
    _git(repo, "add", str(rec_path.relative_to(repo)))
    _git(repo, "commit", "-qm", "tampered receipt")
    res_tamper = cns_proof.check_receipt_head_freshness(repo, cpath)
    assert res_tamper["ok"] is False
    assert res_tamper["receipt_sha_valid"] is False
    assert any("sha-256" in r.lower() for r in res_tamper["reasons"])


def test_check_receipt_head_freshness_missing_receipt_and_bad_paths_fail_closed(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_epic_repo(tmp_path, "fresh_missing")
    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(ep, "S1-01", "Unverified card", "S1", status="done", owns_paths=["src/app.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add unverified card")

    res_no_rec = cns_proof.check_receipt_head_freshness(repo, cpath)
    assert res_no_rec["ok"] is False
    assert res_no_rec["receipt_sha_valid"] is False
    assert res_no_rec["head_matches"] is False
    assert res_no_rec["receipt_git_head"] is None

    # Missing card file fails closed cleanly
    res_missing = cns_proof.check_receipt_head_freshness(repo, ep_dir / "_cns" / "work" / "NO-SUCH.md")
    assert res_missing["ok"] is False
    assert res_missing["receipt_sha_valid"] is False

    # Outside-repo card symlink fails closed cleanly
    outside = tmp_path / "outside.md"
    outside.write_text("---\nid: S1-99\n---\n", encoding="utf-8")
    escape_link = ep_dir / "_cns" / "work" / "S1-99.md"
    escape_link.symlink_to(outside)
    res_escape = cns_proof.check_receipt_head_freshness(repo, escape_link)
    assert res_escape["ok"] is False
    assert any("outside" in r.lower() for r in res_escape["reasons"])
