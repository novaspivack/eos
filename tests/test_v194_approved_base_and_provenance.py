"""Regression tests for EOS v1.9.4 S1-07: Approved-Base Validation Policy, Signed Build Provenance & public_ref Schema."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_doctor  # noqa: E402
import eos_privacy  # noqa: E402
import eos_proof  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_config.clear_module_hook_cache()
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    epic_mod.clear_repo_config_cache()
    return fake_home


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    name: str,
    *,
    config_patch: dict[str, Any] | None = None,
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"], with_starter=False)

    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_data.setdefault("worktree", {})["enabled"] = False
    cfg_data.setdefault("validate", {})["worktree_check"] = False
    if config_patch:
        for k, v in config_patch.items():
            if isinstance(v, dict) and isinstance(cfg_data.get(k), dict):
                cfg_data[k].update(v)
            else:
                cfg_data[k] = v
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Approved Base Test Epic", light=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v1'\n", encoding="utf-8")
    (repo / "secrets_vault").mkdir(exist_ok=True)
    (repo / "secrets_vault" / "keys.txt").write_text("base-secret\n", encoding="utf-8")
    (repo / "holdouts").mkdir(exist_ok=True)
    (repo / "holdouts" / "eval.py").write_text("SCORE = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "initial base commit")
    return repo, ep_dir


def _make_done_card(
    repo: Path,
    ep_dir: Path,
    card_id: str = "S1-01",
    *,
    owns_paths: list[str] | None = None,
    agent: str = "claude-coder",
    skeptic_by: str = "gemini-verifier",
    writer_model_family: str = "claude",
    auditor_model_family: str = "gemini",
    skip_cross_model: bool = False,
) -> Path:
    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(
        ep,
        card_id,
        f"Task {card_id}",
        "S1",
        status="todo",
        owns_paths=owns_paths if owns_paths is not None else ["src/app.py"],
        acceptance="- [x] Verified cleanly",
        extra_meta={
            "writer_model_family": writer_model_family,
            "auditor_model_family": auditor_model_family,
        },
    )
    epic_mod.claim_card(ep, card_id, agent=agent)
    ok_script = repo.parent / f"ok_verify_{repo.name}.py"
    if not ok_script.exists():
        ok_script.write_text("print('verified ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, card_id, [sys.executable, str(ok_script)], agent=agent)
    epic_mod.release_card(
        ep,
        card_id,
        status="done",
        agent=agent,
        note="Completed cleanly",
        skeptic_by=skeptic_by,
        auditor_model_family=auditor_model_family,
        skip_cross_model=skip_cross_model,
    )
    return cpath


# ---------------------------------------------------------------------------
# (a) Approved-Base Monotonic Enforcement Against PR Policy Weakening
# ---------------------------------------------------------------------------


def test_pr_branch_cannot_weaken_protected_paths_or_pr_proof_rules(tmp_path: Path) -> None:
    base_cfg_patch = {
        "security": {
            "require_signed_commits": False,
            "protected_paths": [
                "eos/**",
                ".github/**",
                "secrets_vault/**",
            ],
        },
        "holdout": {
            "paths": ["holdouts/**"],
        },
        "pr_proof": {
            "strict_scope": True,
            "require_verified": True,
            "require_cross_model": True,
            "require_head_match": True,
            "allow_unlinked_prs": False,
            "max_changed_files": 5,
            "max_changed_lines": 50,
        },
    }
    repo, ep_dir = _init_repo(tmp_path, "weaken_repo", config_patch=base_cfg_patch)
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Create PR branch from base, then weaken eos/eos_repo_config.yaml on the PR branch
    _git(repo, "checkout", "-qb", "pr-weaken")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    weak_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    weak_cfg["security"]["protected_paths"] = ["eos/**"]  # drops secrets_vault/** and .github/**
    weak_cfg["holdout"]["paths"] = []  # drops holdouts/**
    weak_cfg["pr_proof"] = {
        "strict_scope": False,
        "require_verified": False,
        "require_cross_model": False,
        "require_head_match": False,
        "allow_unlinked_prs": True,
        "allowed_unowned_globs": ["src/**", "secrets_vault/**"],
        "max_changed_files": 999,
        "max_changed_lines": 99999,
    }
    cfg_path.write_text(yaml.safe_dump(weak_cfg, sort_keys=False), encoding="utf-8")

    # Also attempt a protected-path edit (secrets_vault/keys.txt) + same-model self-audit
    (repo / "secrets_vault" / "keys.txt").write_text("tampered-secret\n", encoding="utf-8")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2'\n", encoding="utf-8")
    _make_done_card(
        repo,
        ep_dir,
        "S1-01",
        owns_paths=["src/app.py"],
        agent="claude-coder",
        skeptic_by="claude-reviewer",
        writer_model_family="claude",
        auditor_model_family="claude",
        skip_cross_model=True,
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "weaken config and touch secrets_vault")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res["policy_source"] == "approved_base_monotonic"
    assert res["approved_base_commit"] == base_sha
    assert res["base_policy_weakening_detected"] is True
    assert res["base_policy_weakening_findings"], res
    assert res["require_verified"] is True
    assert res["require_cross_model"] is True
    assert res["strict_scope"] is True
    assert res["require_head_match"] is True
    assert res["allow_unlinked_prs"] is False
    assert res["max_changed_files"] == 5
    assert res["max_changed_lines"] == 50

    # Base protected_paths enforced: secrets_vault/keys.txt caught as protected_escape!
    assert "secrets_vault/keys.txt" in res["blast_radius"]["protected_escapes"]
    assert res["verdict"] == "fail_protected_scope_creep"
    assert res["passed"] is False
    assert res["exit_code"] == 1
    assert "Base Policy Weakening Attempted" in res["markdown"]

    # Even with diff_paths scoped strictly to src/app.py, same-model audit still fails base require_cross_model=True
    res_cm = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res_cm["policy_source"] == "approved_base_monotonic"
    assert res_cm["base_policy_weakening_detected"] is True
    assert res_cm["require_cross_model"] is True
    assert res_cm["require_verified"] is True
    assert res_cm["verdict"] == "fail_cross_model_signoff"
    assert res_cm["passed"] is False
    assert res_cm["exit_code"] == 1

    # Also verify missing receipt still fails when PR branch disabled require_verified=false
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-02",
        "Unverified card",
        "S1",
        status="done",
        owns_paths=["src/app.py"],
        acceptance="- [x] Claimed without verify",
        extra_meta={"writer_model_family": "claude", "auditor_model_family": "gemini"},
    )
    res_unverified = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-02"],
        diff_paths=["src/app.py"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res_unverified["require_verified"] is True
    assert res_unverified["base_policy_weakening_detected"] is True
    assert res_unverified["verdict"] == "fail_stale_or_invalid_evidence"
    assert res_unverified["passed"] is False
    assert res_unverified["exit_code"] == 1


def test_pr_branch_weakening_holdout_and_numeric_ceilings_and_merge_base(tmp_path: Path) -> None:
    base_cfg_patch = {
        "holdout": {"paths": ["holdouts/**"]},
        "pr_proof": {
            "require_cross_model": False,
            "max_changed_files": 4,
            "max_changed_lines": 5,
        },
    }
    repo, ep_dir = _init_repo(tmp_path, "ceil_repo", config_patch=base_cfg_patch)
    merge_base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Create PR branch from merge_base_sha
    _git(repo, "checkout", "-qb", "pr-ceil")

    # Advance main AFTER PR forked with a different commit to verify merge-base(base, head) is used
    _git(repo, "checkout", "-q", "main")
    (repo / "README.md").write_text("# Main advanced\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-qm", "advance main after branch")

    # Back on PR branch: raise max_changed_lines and delete holdout.paths, plus exceed 5 lines
    _git(repo, "checkout", "-q", "pr-ceil")
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    weak_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    weak_cfg["holdout"]["paths"] = []
    weak_cfg["pr_proof"]["max_changed_lines"] = 500
    cfg_path.write_text(yaml.safe_dump(weak_cfg, sort_keys=False), encoding="utf-8")
    (repo / "src" / "app.py").write_text(
        "\n".join(f"line_{i} = {i}" for i in range(12)) + "\n",
        encoding="utf-8",
    )
    _make_done_card(
        repo,
        ep_dir,
        "S1-01",
        owns_paths=["src/app.py"],
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "pr exceeds base max_changed_lines")

    res = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res["policy_source"] == "approved_base_monotonic"
    assert res["approved_base_commit"] == merge_base_sha
    assert res["base_policy_weakening_detected"] is True
    assert res["max_changed_lines"] == 5
    assert res["blast_radius_ceiling_exceeded"] is True
    assert res["passed"] is False
    assert res["exit_code"] == 1


# ---------------------------------------------------------------------------
# (b) & (c) Tightening Policy Respected & Clean Unchanged Policy Passes
# ---------------------------------------------------------------------------


def test_pr_branch_tightening_respected_and_clean_unchanged_passes(tmp_path: Path) -> None:
    base_cfg_patch = {
        "pr_proof": {
            "strict_scope": False,
            "require_cross_model": False,
            "max_changed_files": 20,
        },
    }
    repo, ep_dir = _init_repo(tmp_path, "tighten_repo", config_patch=base_cfg_patch)
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # (c) Clean PR with unchanged policy passes cleanly with policy_source == "approved_base_monotonic"
    _git(repo, "checkout", "-qb", "pr-clean")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2-clean'\n", encoding="utf-8")
    _make_done_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "clean verified PR")

    res_clean = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res_clean["policy_source"] == "approved_base_monotonic"
    assert res_clean["approved_base_commit"] == base_sha
    assert res_clean["base_policy_weakening_detected"] is False
    assert res_clean["base_policy_weakening_findings"] == []
    assert res_clean["verdict"] == "pass_verified"
    assert res_clean["passed"] is True
    assert res_clean["exit_code"] == 0
    assert res_clean["merge_confidence"]["level"] in ("HIGH", "MEDIUM")

    # (b) PR branch that TIGHTENS policy (enables strict_scope, lowers max_changed_files to 1, adds protected_path)
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    tight_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    tight_cfg["security"]["protected_paths"] = [*eos_config.get_protected_paths(tight_cfg), "src/critical.py"]
    tight_cfg["pr_proof"]["strict_scope"] = True
    tight_cfg["pr_proof"]["max_changed_files"] = 1
    cfg_path.write_text(yaml.safe_dump(tight_cfg, sort_keys=False), encoding="utf-8")
    (repo / "src" / "extra.py").write_text("EXTRA = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "tighten policy on PR branch")

    res_tight = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py", "src/extra.py"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res_tight["policy_source"] == "approved_base_monotonic"
    assert res_tight["base_policy_weakening_detected"] is False
    assert res_tight["strict_scope"] is True
    assert res_tight["max_changed_files"] == 1
    assert res_tight["blast_radius_ceiling_exceeded"] is True
    assert res_tight["verdict"] == "fail_scope_creep"
    assert res_tight["passed"] is False
    assert res_tight["exit_code"] == 1

    # Also verify candidate-added protected_paths entry ("src/critical.py") is enforced
    res_tight_prot = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/critical.py"],
        base="main",
        head="HEAD",
        strict=True,
    )
    assert res_tight_prot["verdict"] == "fail_protected_scope_creep"
    assert res_tight_prot["passed"] is False
    assert res_tight_prot["exit_code"] == 1


def test_malformed_base_yaml_fails_closed_and_no_base_preserves_compat(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "malformed_base")
    _make_done_card(repo, ep_dir, "S1-01", owns_paths=["src/app.py"])
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "clean card commit")

    # Without base -> working_tree backward compatibility
    res_no_base = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        diff_paths=["src/app.py"],
        strict=True,
    )
    assert res_no_base["policy_source"] == "working_tree"
    assert res_no_base["approved_base_commit"] is None
    assert res_no_base["base_policy_weakening_detected"] is False
    assert res_no_base["passed"] is True

    # Commit malformed YAML at base branch BEFORE PR branch forks -> merge-base is malformed -> must fail closed!
    _git(repo, "checkout", "-q", "main")
    (repo / "eos" / "eos_repo_config.yaml").write_text("pr_proof: [unclosed\n", encoding="utf-8")
    _git(repo, "add", "eos/eos_repo_config.yaml")
    _git(repo, "commit", "-qm", "malformed base config")

    _git(repo, "checkout", "-qb", "pr-after-bad-base")
    (repo / "eos" / "eos_repo_config.yaml").write_text("version: 1\npr_proof: {}\n", encoding="utf-8")
    (repo / "src" / "app.py").write_text("def hello():\n    return 'v2-fixed'\n", encoding="utf-8")
    _git(repo, "add", "eos/eos_repo_config.yaml", "src/app.py")
    _git(repo, "commit", "-qm", "pr commit after malformed base")
    res_bad_yaml = eos_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base="main",
        head="HEAD",
        strict=False,
    )
    assert res_bad_yaml["passed"] is False
    assert res_bad_yaml["exit_code"] == 1
    assert res_bad_yaml["overall_status"] == "fail_invalid_base_policy"
    assert res_bad_yaml["base_policy_error"] is not None
    assert res_bad_yaml["merge_confidence"]["level"] == "LOW"


# ---------------------------------------------------------------------------
# (d) Signed Release Build Provenance in .github/workflows/publish-pypi.yml
# ---------------------------------------------------------------------------


def test_publish_pypi_workflow_has_sha_pinned_attest_build_provenance() -> None:
    wf_path = ROOT / ".github" / "workflows" / "publish-pypi.yml"
    doc = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    assert doc["permissions"] == {"contents": "read"}

    build_job = doc["jobs"]["build-and-smoke"]
    perms = build_job.get("permissions") or {}
    assert perms.get("contents") == "read"
    assert perms.get("id-token") == "write"
    assert perms.get("attestations") == "write"

    attest_steps = [
        st
        for st in build_job.get("steps") or []
        if str(st.get("uses") or "").startswith("actions/attest-build-provenance@")
    ]
    assert len(attest_steps) == 1
    step = attest_steps[0]
    assert step["uses"] == "actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8"
    assert step["with"]["subject-path"] == "dist/*"

    # Verify DOC-13 workflow hygiene check passes with zero findings on publish-pypi.yml
    doc13_findings = [
        f
        for f in eos_doctor._scan_github_workflow_hygiene(ROOT)
        if f.get("path") == ".github/workflows/publish-pypi.yml"
    ]
    assert doc13_findings == [], doc13_findings


# ---------------------------------------------------------------------------
# (e) Private Card with public_ref: EPIC_033_GOV Validates Cleanly
# ---------------------------------------------------------------------------


def test_private_card_with_public_ref_validates_with_zero_errors(tmp_path: Path) -> None:
    repo, _ = _init_repo(tmp_path, "pubref_repo")
    # Configure a .gitignored private stream and create a private epic + private card with public_ref
    gitignore = repo / ".gitignore"
    gitignore.write_text(
        gitignore.read_text(encoding="utf-8") + "internal/private/\n",
        encoding="utf-8",
    )
    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_data["streams"] = [
        {
            "id": "priv_notes",
            "title": "Private Notes",
            "kind": "epics_dir",
            "path": "internal/private/epics",
            "private": True,
            "visibility": "local_private",
        }
    ]
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    priv_ep_dir = repo / "internal" / "private" / "epics" / "EPIC_901_PRV"
    epic_mod.init_epic(priv_ep_dir, "EPIC_901_PRV", "Private Stream Epic", light=True)
    ep = epic_mod.load_epic(priv_ep_dir)
    card_path = epic_mod.new_card(
        ep,
        "S1-01",
        "Private companion card",
        "S1",
        status="todo",
        scope="Private design notes referencing public epic.",
        acceptance="- [ ] Reviewed internally.",
        extra_meta={
            "visibility": "private",
            "public_ref": "EPIC_033_GOV",
        },
    )
    assert card_path.is_file()

    # Validate via epic.py validate (Python API + subprocess CLI)
    rep = epic_mod.validate(epic_mod.load_epic(priv_ep_dir))
    assert rep.errors == [], rep.errors

    assert eos_privacy.check_priv06_references(repo, card_path=card_path) == []

    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(FRAMEWORK), env.get("PYTHONPATH", "")]).strip(os.pathsep)
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "validate", "--epic", str(priv_ep_dir)],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
