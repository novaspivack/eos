"""Comprehensive regression tests for EOS v1.5.2 Core Engine, Concurrency, Proof Gate, Orchestrator, Board, Worktree, Rewind & Diff fixes."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_diff  # noqa: E402
import eos_orchestrator  # noqa: E402
import eos_proof  # noqa: E402
import eos_rewind  # noqa: E402
import eos_security  # noqa: E402
import eos_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(tmp_path / "nonexistent_master_policy.yaml"))
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.delenv("EOS_SESSION_ID", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _init_git_repo(
    tmp_path: Path,
    name: str,
    *,
    config_extra: str = "",
    init_epic: bool = True,
) -> tuple[Path, Path | None]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"])
    if config_extra:
        cfg_p = repo / "eos" / "eos_repo_config.yaml"
        cfg_p.write_text(cfg_p.read_text(encoding="utf-8") + "\n" + config_extra, encoding="utf-8")
    ep_dir: Path | None = None
    if init_epic:
        ep_dir = repo / "specs" / "EPIC_001_TST"
        epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Audit Test Epic", light=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial commit")
    return repo, ep_dir


# ---------------------------------------------------------------------------
# 1. eos_proof.py: Wildcards, 1-Commit SHA Integrity, base=None Diff, Missing Evidence, Mutated Callout
# ---------------------------------------------------------------------------


def test_blast_radius_structural_broad_wildcard_rejection() -> None:
    broad_patterns = [
        "**/**",
        "*/**",
        "**/*.*",
        "?*/**",
        "*/*",
        "*",
        "**",
        "**/*",
        "./**",
        "[a-z]*/**",
        ".",
    ]
    for pat in broad_patterns:
        res = eos_proof.classify_blast_radius(
            diff_paths=[".github/workflows/ci.yml", ".env.production", "src/app.py"],
            owns_paths=[pat],
            protected_paths=eos_security.DEFAULT_PROTECTED_PATHS,
        )
        assert sorted(res["protected_escapes"]) == [".env.production", ".github/workflows/ci.yml"], f"failed for {pat!r}"
        assert res["protected_outside_owns"] is True, f"failed for {pat!r}"
        assert res["in_scope"] == ["src/app.py"], f"non-protected match failed for {pat!r}"

    # Wildcard extension pattern with zero literal prefix segments also cannot own protected paths
    res_yml = eos_proof.classify_blast_radius(
        diff_paths=[".github/workflows/ci.yml", "config.yml"],
        owns_paths=["*.yml"],
        protected_paths=eos_security.DEFAULT_PROTECTED_PATHS,
    )
    assert res_yml["protected_escapes"] == [".github/workflows/ci.yml"]
    assert res_yml["in_scope"] == ["config.yml"]

    # Literal non-wildcard prefix segment (e.g. .github/**) IS permitted when explicitly owned
    res_prefixed = eos_proof.classify_blast_radius(
        diff_paths=[".github/workflows/ci.yml", "src/app.py"],
        owns_paths=[".github/**", "src/app.py"],
        protected_paths=eos_security.DEFAULT_PROTECTED_PATHS,
    )
    assert res_prefixed["protected_escapes"] == []
    assert res_prefixed["protected_outside_owns"] is False
    assert sorted(res_prefixed["in_scope"]) == [".github/workflows/ci.yml", "src/app.py"]


def test_single_commit_waiver_fails_closed_when_owned_files_sha256_stripped(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_repo(tmp_path, "stripped_sha_repo")
    assert ep_dir is not None
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    ep = epic_mod.load_epic(ep_dir)

    epic_mod.new_card(
        ep,
        "S1-01",
        "1-commit card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Tested",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, "S1-01", agent="claude-dev")
    (repo / "src" / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="claude-dev")

    # Strip Owned Files SHA-256 line from receipt before release/commit
    rec_path = ep_dir / "evidence" / "verify-S1-01.log"
    stripped = "\n".join(
        ln for ln in rec_path.read_text(encoding="utf-8").splitlines()
        if not ln.startswith("Owned Files SHA-256:")
    ) + "\n"
    rec_path.write_text(stripped, encoding="utf-8")

    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent="claude-dev",
        note="Released",
        skeptic_by="gemini-rev",
        auditor_model_family="gemini",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "single commit with stripped Owned Files SHA-256")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res["verdict"] == "fail_stale_or_invalid_evidence"
    assert res["passed"] is False
    assert res["exit_code"] == 1
    assert res["cards"][0]["head_drifted"] is True
    assert "missing Owned Files SHA-256" in (res["cards"][0]["verify_receipts"][0]["drift_reason"] or "")


def test_run_pr_proof_check_base_none_computes_head_diff_and_root_commit(tmp_path: Path) -> None:
    # 1. Multi-commit repo with base=None computes HEAD~1..HEAD and detects unowned edits
    repo, ep_dir = _init_git_repo(tmp_path, "base_none_repo")
    assert ep_dir is not None
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Scoped card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Tested",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, "S1-01", agent="claude-dev")
    (repo / "src" / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent="claude-dev",
        note="Done",
        skeptic_by="gemini-rev",
        auditor_model_family="gemini",
    )
    (repo / "unowned.py").write_text("EXTRA = True\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "commit touching unowned.py")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=None,
        strict=True,
        strict_scope=True,
    )
    assert "unowned.py" in res["blast_radius"]["unowned_non_protected"]
    assert res["verdict"] == "fail_scope_creep"
    assert res["exit_code"] == 1

    # 2. Root-commit repo with base=None uses diff-tree --root
    root_repo = tmp_path / "root_only_repo"
    root_repo.mkdir()
    _git(root_repo, "init", "-q", "-b", "main")
    _git(root_repo, "config", "user.email", "tester@example.com")
    _git(root_repo, "config", "user.name", "Tester")
    installer.install(root_repo, modules=["github_bridge"])
    ep_r_dir = root_repo / "specs" / "EPIC_001_ROT"
    epic_mod.init_epic(ep_r_dir, "EPIC_001_ROT", "Root Epic", light=True)
    ep_r = epic_mod.load_epic(ep_r_dir)
    (root_repo / "src").mkdir()
    (root_repo / "src" / "app.py").write_text("X = 1\n", encoding="utf-8")
    (root_repo / "extra.py").write_text("Y = 2\n", encoding="utf-8")
    epic_mod.new_card(
        ep_r,
        "S1-01",
        "Root card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Tested",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep_r, "S1-01", agent="claude-dev")
    epic_mod.run_card_verification(ep_r, "S1-01", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
    epic_mod.release_card(
        ep_r,
        "S1-01",
        status="done",
        agent="claude-dev",
        note="Done",
        skeptic_by="gemini-rev",
        auditor_model_family="gemini",
    )
    _git(root_repo, "add", "-A")
    _git(root_repo, "commit", "-qm", "root commit")

    res_root = eos_proof.run_pr_proof_check(
        root_repo,
        epic_path=ep_r_dir,
        card_ids=["S1-01"],
        base=None,
        strict=True,
        strict_scope=True,
    )
    assert "extra.py" in res_root["blast_radius"]["unowned_non_protected"]
    assert res_root["verdict"] == "fail_protected_scope_creep"


def test_missing_deleted_evidence_ref_fails_and_mutated_receipt_callout_surfaces(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_repo(tmp_path, "missing_ev_repo")
    assert ep_dir is not None
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    ep = epic_mod.load_epic(ep_dir)

    (repo / "src" / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "edit app")

    cpath = epic_mod.new_card(
        ep,
        "S1-01",
        "Missing evidence card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Tested",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    epic_mod.claim_card(ep, "S1-01", agent="claude-dev")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent="claude-dev",
        note="Done",
        skeptic_by="gemini-rev",
        auditor_model_family="gemini",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "verify and close")

    # Mutated receipt callout should appear in Markdown when receipt/status changed in PR
    res_mutated = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
    )
    assert res_mutated["verdict"] == "pass_verified"
    assert res_mutated["receipts"]["mutated_in_pr"] == 1
    assert "Warning — Receipt/Status Mutated in PR" in res_mutated["markdown"]

    # Adding a non-file URL evidence ref does not fail
    txt = cpath.read_text(encoding="utf-8")
    _fm, _b, fm_end = epic_mod.split_front_matter(txt)
    lines = txt.splitlines()
    cur_card = epic_mod.parse_card(cpath)
    epic_mod.set_front_matter(
        lines,
        fm_end,
        {"evidence": list(cur_card.lst("evidence")) + ["https://example.com/ci/123"]},
        cpath.name,
    )
    epic_mod.atomic_write_text(cpath, "\n".join(lines) + "\n", encoding="utf-8")
    res_url = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert res_url["verdict"] == "pass_verified"

    # Adding a deleted/unresolvable verify receipt or file path fails cleanly
    txt2 = cpath.read_text(encoding="utf-8")
    _fm2, _b2, fm_end2 = epic_mod.split_front_matter(txt2)
    lines2 = txt2.splitlines()
    cur_card2 = epic_mod.parse_card(cpath)
    epic_mod.set_front_matter(
        lines2,
        fm_end2,
        {"evidence": list(cur_card2.lst("evidence")) + ["evidence/verify-S1-01-deleted.log"]},
        cpath.name,
    )
    epic_mod.atomic_write_text(cpath, "\n".join(lines2) + "\n", encoding="utf-8")

    res_missing = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert res_missing["verdict"] == "fail_stale_or_invalid_evidence"
    assert res_missing["exit_code"] == 1
    assert res_missing["cards"][0]["receipts_valid"] is False
    assert "evidence/verify-S1-01-deleted.log" in res_missing["cards"][0]["missing_evidence"]
    assert any("verify-S1-01-deleted.log" in r for r in res_missing["remediation"])


# ---------------------------------------------------------------------------
# 2. eos_orchestrator.py + eos_proof.py: Cross-Epic Skeptic, Unified Attribution, Parent Monotonicity
# ---------------------------------------------------------------------------


def test_orchestrator_tick_remediates_skeptic_findings_across_all_epics(tmp_path: Path) -> None:
    repo, ep1_dir = _init_git_repo(
        tmp_path,
        "multi_epic_tick",
        config_extra=(
            "team:\n"
            "  mode: multi_user\n"
            "  leader: owner\n"
            "  members:\n"
            "    - handle: owner\n"
            "      role: leader\n"
            "orchestrator:\n"
            "  enabled: true\n"
            "  mode: balanced\n"
            "  authority_matrix:\n"
            "    skeptic_spot_check: auto_decide\n"
            "    regression_bug_card: auto_decide\n"
            "skeptic:\n"
            "  enabled: true\n"
            "  reopen_on_defect: true\n"
            "  open_bug_on_defect: false\n"
        ),
    )
    assert ep1_dir is not None
    ep2_dir = repo / "specs" / "EPIC_002_TWO"
    epic_mod.init_epic(ep2_dir, "EPIC_002_TWO", "Second Epic", light=True)

    ep1 = epic_mod.load_epic(ep1_dir)
    ep2 = epic_mod.load_epic(ep2_dir)

    for ep_obj, cid in ((ep1, "S1-01"), (ep1, "S1-02"), (ep2, "S1-01")):
        epic_mod.new_card(
            ep_obj,
            cid,
            f"Corner cut {cid}",
            "S1",
            status="todo",
            acceptance="- [ ] Unchecked box",
        )
        epic_mod.set_status(ep_obj, cid, "done", note="Skipped verification")

    tick = eos_orchestrator.orchestrator_tick(repo, apply=True, by="master-orchestrator")
    sk_actions = [a for a in tick["actions"] if a["action"] == "skeptic_spot_check"]
    assert len(sk_actions) == 3
    assert all(a["executed"] is True for a in sk_actions)

    # Both epics must have been remediated (and EPIC_001_TST remediated once for both cards)
    sk_applied = [r for r in tick["applied_results"] if r["action"] == "skeptic_spot_check"]
    assert len(sk_applied) == 2

    assert epic_mod.parse_card(ep1.work / "S1-01.md").status == "todo"
    assert epic_mod.parse_card(ep1.work / "S1-02.md").status == "todo"
    assert epic_mod.parse_card(ep2.work / "S1-01.md").status == "todo"


def test_cross_model_parity_skeptic_by_inference_attestation_and_allowlists(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_repo(
        tmp_path,
        "cm_parity_repo",
        config_extra=(
            "skeptic:\n"
            "  enabled: true\n"
            "  auto_on_done: true\n"
            "  require_different_model_family: true\n"
            "  enforce_cross_model_attestation: true\n"
            "  reopen_on_defect: true\n"
        ),
    )
    assert ep_dir is not None
    ep = epic_mod.load_epic(ep_dir)
    ev = ep_dir / "evidence" / "ok.txt"
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text("ok\n", encoding="utf-8")

    def _make_card(cid: str, *, extra_meta: dict[str, Any] | None = None) -> Path:
        p = epic_mod.new_card(
            ep,
            cid,
            f"Parity {cid}",
            "S1",
            status="todo",
            owns_paths=["src/app.py"],
            evidence=["evidence/ok.txt"],
            acceptance="- [x] Verified",
            key_facts="Verified via pytest exit 0.",
            extra_meta=extra_meta,
        )
        txt = p.read_text(encoding="utf-8")
        p.write_text(txt, encoding="utf-8")
        return p

    # 1. Omit auditor_model_family, pass skeptic_by='gemini-verifier' -> inferred google_gemini -> passes BOTH!
    _make_card("S1-01")
    epic_mod.claim_card(ep, "S1-01", agent="claude-dev", model_family="claude-sonnet-4-5")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
    epic_mod.release_card(
        ep,
        "S1-01",
        status="done",
        agent="claude-dev",
        note="Verified cleanly",
        skeptic_by="gemini-verifier",
    )
    assert epic_mod.parse_card(ep.work / "S1-01.md").status == "done"
    proof_ok = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert proof_ok["verdict"] == "pass_verified"
    assert proof_ok["cards"][0]["cross_model"]["auditor_model_family"] == "google_gemini"

    # 2. Omit auditor_model_family, pass skeptic_by='claude-verifier' -> inferred same family -> denied!
    _make_card("S1-02")
    epic_mod.claim_card(ep, "S1-02", agent="claude-dev", model_family="claude-sonnet-4-5")
    epic_mod.run_card_verification(ep, "S1-02", [sys.executable, "-c", "print('ok')"], agent="claude-dev")
    with pytest.raises(epic_mod.SkepticQaError) as exc_same:
        epic_mod.release_card(
            ep,
            "S1-02",
            status="done",
            agent="claude-dev",
            note="Same family handle",
            skeptic_by="claude-verifier",
        )
    assert any(d["code"] == "same_model_family_denied" for d in exc_same.value.defects)

    # 3. eos_proof enforces enforce_cross_model_attestation and allowed_writer/auditor_models identically
    c3_path = _make_card(
        "S1-03",
        extra_meta={"writer_model_family": "google_gemini", "auditor_model_family": "openai"},
    )
    epic_mod.claim_card(ep, "S1-03", agent="worker-x", session_tool="claude-code", model_family="google_gemini")
    epic_mod.run_card_verification(ep, "S1-03", [sys.executable, "-c", "print('ok')"], agent="worker-x")
    # Force done in frontmatter (with valid evidence_hashes) to test eos_proof attestation validation directly
    cur_c3 = epic_mod.parse_card(c3_path)
    ev_hashes3 = epic_mod.compute_card_evidence_hashes(ep, cur_c3.lst("evidence"), repo_root=repo)
    txt3 = c3_path.read_text(encoding="utf-8")
    _fm3, _b3, fm_end3 = epic_mod.split_front_matter(txt3)
    lines3 = txt3.splitlines()
    epic_mod.set_front_matter(
        lines3,
        fm_end3,
        {
            "status": "done",
            "skeptic_by": "openai-rev",
            "writer_tool": "claude-code",
            "auditor_model_family": "openai",
            "evidence_hashes": ev_hashes3,
        },
        c3_path.name,
    )
    epic_mod.atomic_write_text(c3_path, "\n".join(lines3) + "\n", encoding="utf-8")

    proof_att = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-03"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert proof_att["verdict"] == "fail_cross_model_signoff"
    assert "attestation conflict" in (proof_att["cards"][0]["cross_model"]["summary"] or "")

    # 4. allowed_writer_models / allowed_auditor_models enforced in eos_proof
    cfg_p = repo / "eos" / "eos_repo_config.yaml"
    cfg_p.write_text(
        "repo_id: cm-allowlist\n"
        "approval_authority: Owner\n"
        "tool_path: eos/epic.py\n"
        "skeptic:\n"
        "  enabled: true\n"
        "  require_different_model_family: true\n"
        "  allowed_writer_models: [openai]\n"
        "  allowed_auditor_models: [anthropic_claude]\n",
        encoding="utf-8",
    )
    proof_allow = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert proof_allow["verdict"] == "fail_cross_model_signoff"
    assert "disallowed writer model" in (proof_allow["cards"][0]["cross_model"]["summary"] or "")


def test_parent_allow_unknown_model_family_false_cannot_be_widened_by_project(tmp_path: Path) -> None:
    # 1. Direct parent_policy dict with allow_unknown_model_family: False
    child, _ = _init_git_repo(
        tmp_path,
        "child_direct",
        config_extra="skeptic:\n  allow_unknown_model_family: true\n",
        init_epic=False,
    )
    pol_direct = eos_orchestrator.effective_policy(
        child,
        parent_policy={"skeptic": {"allow_unknown_model_family": False}},
    )
    assert pol_direct["skeptic"]["allow_unknown_model_family"] is False
    assert any(c["field"] == "skeptic.allow_unknown_model_family" for c in pol_direct["clamped_overrides"])

    # 2. Recursive parent_repo with allow_unknown_model_family: False in config
    parent_locked, _ = _init_git_repo(
        tmp_path,
        "parent_locked",
        config_extra=(
            "orchestrator:\n  enabled: true\n  mode: balanced\n"
            "skeptic:\n  allow_unknown_model_family: false\n"
        ),
        init_epic=False,
    )
    child_rec, _ = _init_git_repo(
        tmp_path,
        "child_rec",
        config_extra=(
            f"orchestrator:\n  enabled: true\n  mode: balanced\n  escalation_target: parent_orchestrator\n"
            f"  parent_repo: {parent_locked}\n"
            "skeptic:\n  allow_unknown_model_family: true\n"
        ),
        init_epic=False,
    )
    pol_rec = eos_orchestrator.effective_policy(child_rec)
    assert pol_rec["skeptic"]["allow_unknown_model_family"] is False
    assert any(c["field"] == "skeptic.allow_unknown_model_family" for c in pol_rec["clamped_overrides"])

    # 3. Recursive parent_repo that did NOT configure allow_unknown_model_family -> child can still enable True
    parent_unset, _ = _init_git_repo(
        tmp_path,
        "parent_unset",
        config_extra="orchestrator:\n  enabled: true\n  mode: balanced\n",
        init_epic=False,
    )
    child_open, _ = _init_git_repo(
        tmp_path,
        "child_open",
        config_extra=(
            f"orchestrator:\n  enabled: true\n  mode: balanced\n  escalation_target: parent_orchestrator\n"
            f"  parent_repo: {parent_unset}\n"
            "skeptic:\n  allow_unknown_model_family: true\n"
        ),
        init_epic=False,
    )
    pol_open = eos_orchestrator.effective_policy(child_open)
    assert pol_open["skeptic"]["allow_unknown_model_family"] is True


# ---------------------------------------------------------------------------
# 3. eos_board.py: Non-Mutating Readers, Monotonic ack_human_attention, Empty eff_sid Presence
# ---------------------------------------------------------------------------


def test_board_read_paths_are_strictly_non_mutating_on_corrupt_files(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path, "board_ro_repo", init_epic=False)
    bdir = eos_board.board_dir(repo)
    bdir.mkdir(parents=True, exist_ok=True)
    msg_path = bdir / "messages.jsonl"
    ctrl_path = bdir / "control.json"

    raw_msgs = '{"id":"MSG-1","ts":"2026-12-09T00:00:00Z","from_agent":"a","to":"@all","kind":"directive","priority":"high","message":"hello"}\n{corrupt_json\n'
    raw_ctrl = "{corrupt_control_json"
    msg_path.write_text(raw_msgs, encoding="utf-8")
    ctrl_path.write_text(raw_ctrl, encoding="utf-8")

    # Read paths must NOT quarantine or rewrite corrupt files
    msgs = eos_board.read_messages(repo)
    assert len(msgs) == 1
    meta_msgs = eos_board.read_messages_with_meta(repo)
    assert len(meta_msgs["messages"]) == 1
    hits = eos_board.search_messages(repo, query="hello")
    assert len(hits) == 1
    dirs = eos_board.unread_coordinator_directives(repo)
    assert len(dirs) == 1
    ctrl = eos_board.get_control_state(repo)
    assert ctrl["paused"] is True
    assert ctrl["corrupted"] is True

    assert msg_path.read_text(encoding="utf-8") == raw_msgs
    assert ctrl_path.read_text(encoding="utf-8") == raw_ctrl
    assert list(bdir.glob("*.corrupt.*")) == []

    # Mutating operation under board_lock repairs & quarantines cleanly
    eos_board.ack_messages(repo, agent="a", up_to="MSG-1")
    assert list(bdir.glob("messages.jsonl.corrupt.*"))
    assert "{corrupt_json" not in msg_path.read_text(encoding="utf-8")


def test_ack_human_attention_missing_id_and_monotonic_cursor(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path, "ack_human_repo", init_epic=False)
    m1 = eos_board.post_message(repo, from_agent="worker", to="@owner", kind="question", message="Q1?")
    m2 = eos_board.post_message(repo, from_agent="worker", to="@owner", kind="question", message="Q2?")

    res_adv = eos_board.ack_human_attention(repo, "owner", up_to_id=m2["id"])
    assert res_adv["found"] is True
    assert res_adv["last_read_id"] == m2["id"]
    assert res_adv["unread_human_count"] == 0

    # Nonexistent up_to_id returns found=False and does NOT blank last_read_id
    res_miss = eos_board.ack_human_attention(repo, "owner", up_to_id="MSG-NONEXISTENT-999")
    assert res_miss["found"] is False
    assert res_miss["last_read_id"] == m2["id"]
    assert res_miss["unread_human_count"] == 0

    # Backward regression to m1 is clamped to m2
    res_back = eos_board.ack_human_attention(repo, "owner", up_to_id=m1["id"])
    assert res_back["found"] is True
    assert res_back.get("clamped") is True
    assert res_back["last_read_id"] == m2["id"]
    assert res_back["unread_human_count"] == 0


def test_empty_session_id_presence_never_hijacks_keyed_session(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path, "presence_sid_repo", init_epic=False)
    eos_board.record_presence(
        repo,
        agent="worker-1",
        session_id="sid-alpha",
        host="host-a",
        card="S1-01",
    )
    eos_board.record_presence(
        repo,
        agent="worker-1",
        session_id="",
        host="host-a",
        card="S1-02",
    )
    sessions = eos_board.list_presence(repo, include_inactive=True)
    by_sid = {s.get("session_id"): s for s in sessions}
    assert "sid-alpha" in by_sid
    assert None in by_sid
    assert by_sid["sid-alpha"]["card"] == "S1-01"
    assert by_sid[None]["card"] == "S1-02"


# ---------------------------------------------------------------------------
# 4. eos_worktree.py: gc_worktrees Prune Safety
# ---------------------------------------------------------------------------


def test_gc_worktrees_skips_prune_when_active_prunable_worktree_skipped(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path, "gc_prune_repo", init_epic=False)
    wt_done = tmp_path / "wt-done"
    wt_active = tmp_path / "wt-active"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_001_TST/S1-01", str(wt_done), "main")
    _git(repo, "worktree", "add", "-b", "eos/EPIC_001_TST/S1-02", str(wt_active), "main")

    # Delete both worktree directories so both become prunable
    shutil.rmtree(wt_done)
    shutil.rmtree(wt_active)

    res = eos_worktree.gc_worktrees(
        repo,
        card_statuses={"S1-01": "done", "S1-02": "in_progress"},
        target_branch="main",
        confirm=True,
    )
    assert res["removed"] == []
    assert any(s["reason"] == "skipped_prune_active_prunable" for s in res["skipped"])
    # Active prunable worktree metadata is STILL intact in git worktree list
    remaining_paths = {Path(w["path"]).name for w in eos_worktree.discover_worktrees(repo)}
    assert "wt-active" in remaining_paths
    assert "wt-done" in remaining_paths

    # Once active card finishes, pruning proceeds cleanly
    res_clean = eos_worktree.gc_worktrees(
        repo,
        card_statuses={"S1-01": "done", "S1-02": "done"},
        target_branch="main",
        confirm=True,
    )
    assert len(res_clean["removed"]) == 2
    remaining_after = {Path(w["path"]).name for w in eos_worktree.discover_worktrees(repo)}
    assert "wt-active" not in remaining_after
    assert "wt-done" not in remaining_after


# ---------------------------------------------------------------------------
# 5. eos_diff.py + eos_rewind.py: Unconditional Parent Symlink Containment
# ---------------------------------------------------------------------------


def test_reclaim_diffs_and_attempts_reject_all_symlinked_ancestors(tmp_path: Path) -> None:
    repo, _ = _init_git_repo(tmp_path, "symlink_contain_repo", init_epic=False)
    outside = tmp_path / "outside_target"
    outside.mkdir()
    (outside / "EPIC_001_TST__S1-01__epoch1.json").write_text('{"secret": "leak"}\n', encoding="utf-8")
    (outside / "epoch_1.json").write_text('{"claim_epoch": 1}\n', encoding="utf-8")

    # 1. Symlinked .eos-local -> outside
    eos_local = repo / ".eos-local"
    eos_local.symlink_to(outside)

    with pytest.raises(ValueError, match="symlink"):
        eos_diff.save_reclaim_diff_snapshot(
            repo,
            epic_id="EPIC_001_TST",
            card_id="S1-01",
            claim_epoch=1,
            diff_payload={"files": [], "diff_text": ""},
        )
    assert eos_diff.load_reclaim_diff_snapshot(repo, epic_id="EPIC_001_TST", card_id="S1-01") is None
    assert eos_diff.prune_reclaim_diff_snapshots(repo, max_keep=0) == 0
    assert (outside / "EPIC_001_TST__S1-01__epoch1.json").exists()

    with pytest.raises(ValueError, match="symlink"):
        eos_rewind.stamp_pre_claim_ref(repo, "EPIC_001_TST", "S1-01", 1)
    assert eos_rewind.load_card_attempts(repo, "EPIC_001_TST", "S1-01") == []

    # 2. Real .eos-local, symlinked reclaim-diffs & attempts/EPIC_001_TST/S1-01 (including dangling)
    eos_local.unlink()
    eos_local.mkdir()
    (eos_local / "reclaim-diffs").symlink_to(outside)
    with pytest.raises(ValueError, match="symlink"):
        eos_diff.save_reclaim_diff_snapshot(
            repo,
            epic_id="EPIC_001_TST",
            card_id="S1-01",
            claim_epoch=1,
            diff_payload={"files": [], "diff_text": ""},
        )

    attempts_epic = eos_local / "attempts" / "EPIC_001_TST"
    attempts_epic.mkdir(parents=True)
    dangling_outside = tmp_path / "does_not_exist_outside"
    (attempts_epic / "S1-01").symlink_to(dangling_outside)
    with pytest.raises(ValueError, match="symlink"):
        eos_rewind.stamp_pre_claim_ref(repo, "EPIC_001_TST", "S1-01", 1)

    wt = tmp_path / "wt_rewind"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_001_TST/S1-01", str(wt), "main")
    arch = eos_rewind.archive_failed_attempt(repo, wt, "EPIC_001_TST", "S1-01", 1, reason="test")
    assert arch["ok"] is False
    assert "symlink" in arch["error"].lower()


# ---------------------------------------------------------------------------
# 6. epic.py: epic_lock TLS Re-Entrancy Safety
# ---------------------------------------------------------------------------


def test_epic_lock_reentrant_refcounting_and_upgrade_guard(tmp_path: Path) -> None:
    repo, ep_dir = _init_git_repo(tmp_path, "lock_reentrant_repo")
    assert ep_dir is not None
    ep = epic_mod.load_epic(ep_dir)
    lock_key = str((ep.eos / ".eos.lock").resolve())

    # 1. Re-entering exclusive inside exclusive refcounts safely without deadlock
    with epic_mod.epic_lock(ep):
        assert lock_key in epic_mod._held_epic_locks()
        with epic_mod.epic_lock(ep):
            assert lock_key in epic_mod._held_epic_locks()
            with epic_mod.epic_lock(ep, shared=True):
                assert lock_key in epic_mod._held_epic_locks()
        assert lock_key in epic_mod._held_epic_locks()
    assert lock_key not in epic_mod._held_epic_locks()

    # 2. Re-entering exclusive inside shared raises RuntimeError instead of deadlocking
    with epic_mod.epic_lock(ep, shared=True):
        with pytest.raises(RuntimeError, match="shared lock"):
            with epic_mod.epic_lock(ep):
                pass
    assert lock_key not in epic_mod._held_epic_locks()

    # 3. Cross-thread exclusion still holds until outer thread exits
    acquired_in_thread = threading.Event()
    release_outer = threading.Event()
    entered_outer = threading.Event()

    def _outer() -> None:
        with epic_mod.epic_lock(ep):
            with epic_mod.epic_lock(ep):
                entered_outer.set()
                release_outer.wait(timeout=5.0)

    def _contender() -> None:
        entered_outer.wait(timeout=5.0)
        with epic_mod.epic_lock(ep):
            acquired_in_thread.set()

    t1 = threading.Thread(target=_outer)
    t2 = threading.Thread(target=_contender)
    t1.start()
    t2.start()
    assert entered_outer.wait(timeout=5.0)
    time.sleep(0.1)
    assert not acquired_in_thread.is_set()
    release_outer.set()
    t1.join(timeout=5.0)
    t2.join(timeout=5.0)
    assert acquired_in_thread.is_set()
