"""Deterministic seeded chaos fuzzing, AST ratchet tests, and exhaustive Python-vs-Lean
parity tests for EOS v1.9.4 Option C Formal Gates (#61, #62, #63) and TLA+ 10-model
sync (EPIC_033_GOV S2-03).
"""

from __future__ import annotations

import itertools
import json
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
LEAN_DIR = ROOT / "formal" / "lean"
TLA_DIR = ROOT / "formal" / "tla"

for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants  # noqa: E402
import cns_config  # noqa: E402
import cns_cross_repo  # noqa: E402
import cns_deps  # noqa: E402
import cns_mandates  # noqa: E402
import cns_plan_gate  # noqa: E402
import cns_proof  # noqa: E402
import cns_remote_leases  # noqa: E402
import export_cns_tables_to_lean as exporter  # noqa: E402
import install as install_mod  # noqa: E402
from modules.github_bridge import bridge as github_bridge  # noqa: E402
import run_tlc  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    cns_mandates.clear_governance_cache()
    return fake_home


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_git_repo(
    tmp_path: Path,
    name: str = "option_c_repo",
    *,
    extra_cfg: dict[str, Any] | None = None,
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n.eos-chat/\neos/cns_local_streams.yaml\n",
        encoding="utf-8",
    )
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["privacy"] = {"repo_posture": "private_may_publish"}
    if extra_cfg:
        cfg_data.update(extra_cfg)
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Initial EOS setup")
    return repo


# ---------------------------------------------------------------------------
# 1. Exhaustive Python-vs-Lean Parity (#61, #62, #63) + Tamper Detection
# ---------------------------------------------------------------------------


def test_lean_63_modules_option_c_parity_and_tamper_detection(tmp_path: Path) -> None:
    root_lean = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    all_mods = sorted((LEAN_DIR / "CnsFormal").glob("*.lean"))
    assert len(all_mods) == 69
    assert len(exporter.generate_lean_files()) == 69

    for mod in (
        "RemoteCasLeaseGateMatrix",
        "ForkContributorClaimGateMatrix",
        "PlanAndQaGateMatrix",
    ):
        assert re.search(rf"^import\s+CnsFormal\.{mod}\s*$", root_lean, flags=re.MULTILINE)
        assert (LEAN_DIR / "CnsFormal" / f"{mod}.lean").is_file()

    for lean_file in sorted(LEAN_DIR.rglob("*.lean")):
        txt = lean_file.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt), f"Found 'sorry' in {lean_file}"
        assert not re.search(r"\baxiom\b", txt), f"Found 'axiom' in {lean_file}"

    assert exporter.check_lean_files(LEAN_DIR) == []

    # #61: RemoteCasLeaseGateMatrix (256 states)
    rc_txt = (LEAN_DIR / "CnsFormal" / "RemoteCasLeaseGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "disabled_remote_never_allows",
        "cas_conflict_always_denied",
        "acquire_never_steals_active_lease",
        "renew_requires_active_and_matching_holder_token",
        "non_human_never_revokes",
        "revoke_without_reason_denied",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", rc_txt), f"Missing theorem {thm} in #61"

    rc_block = rc_txt.split("def evaluateRemoteCasLeaseGate", 1)[1].split("private theorem", 1)[0]
    rc_arms = re.findall(
        r"^\s*\|\s*RemoteLeaseOp\.(\w+),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false)\s*=>\s*RemoteCasLeaseDecision\.(\w+)\s*$",
        rc_block,
        flags=re.MULTILINE,
    )
    assert len(rc_arms) == 256
    rc_map = {
        (op, re_f == "true", cas == "true", act == "true", hol == "true", hum == "true", rsn == "true"): dec
        for op, re_f, cas, act, hol, hum, rsn, dec in rc_arms
    }
    for op in cns_remote_leases.REMOTE_CAS_LEASE_OPS:
        for combo in itertools.product((False, True), repeat=6):
            assert rc_map[(op, *combo)] == cns_remote_leases.evaluate_remote_cas_lease_gate(op, *combo)

    with pytest.raises(ValueError):
        cns_remote_leases.evaluate_remote_cas_lease_gate("steal", True, True, False, True, True, True)

    # #62: ForkContributorClaimGateMatrix (128 states)
    fc_txt = (LEAN_DIR / "CnsFormal" / "ForkContributorClaimGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "fork_mode_disabled_always_denied",
        "unapproved_issue_always_denied",
        "blocked_contributor_always_denied",
        "over_claim_cap_always_denied",
        "active_claim_collision_always_denied",
        "protected_path_contract_denied_for_fork",
        "allow_fork_claim_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", fc_txt), f"Missing theorem {thm} in #62"

    fc_block = fc_txt.split("def evaluateForkContributorClaimGate", 1)[1].split("private theorem", 1)[0]
    fc_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false)\s*=>\s*ForkContributorClaimDecision\.(\w+)\s*$",
        fc_block,
        flags=re.MULTILINE,
    )
    assert len(fc_arms) == 128
    fc_map = {tuple(x == "true" for x in row[:7]): row[7] for row in fc_arms}
    for combo in itertools.product((False, True), repeat=7):
        assert fc_map[combo] == github_bridge.evaluate_fork_contributor_claim_gate(*combo)

    # #63: PlanAndQaGateMatrix (256 states)
    pq_txt = (LEAN_DIR / "CnsFormal" / "PlanAndQaGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "inactive_gate_allows",
        "locked_even_for_human_blocks_override",
        "missing_spec_never_verified",
        "unapproved_plan_digest_never_verified",
        "unsatisfied_crucible_never_verified",
        "stale_playbook_or_qa_never_verified",
        "allow_verified_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", pq_txt), f"Missing theorem {thm} in #63"

    pq_block = pq_txt.split("def evaluatePlanAndQaGate", 1)[1].split("private theorem", 1)[0]
    pq_arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*PlanAndQaGateDecision\.(\w+)\s*$",
        pq_block,
        flags=re.MULTILINE,
    )
    assert len(pq_arms) == 256
    pq_map = {tuple(x == "true" for x in row[:8]): row[8] for row in pq_arms}
    for combo in itertools.product((False, True), repeat=8):
        assert pq_map[combo] == cns_plan_gate.evaluate_plan_and_qa_gate(*combo)

    # Tamper detection for #61, #62, #63
    tmp_lean = tmp_path / "lean_copy"
    shutil.copytree(LEAN_DIR, tmp_lean)
    for fname, old_tok, new_tok in (
        (
            "RemoteCasLeaseGateMatrix.lean",
            "=> RemoteCasLeaseDecision.deny_remote_disabled",
            "=> RemoteCasLeaseDecision.allow_acquire",
        ),
        (
            "ForkContributorClaimGateMatrix.lean",
            "=> ForkContributorClaimDecision.deny_fork_mode_disabled",
            "=> ForkContributorClaimDecision.allow_fork_claim",
        ),
        (
            "PlanAndQaGateMatrix.lean",
            "=> PlanAndQaGateDecision.deny_locked_even_for_human",
            "=> PlanAndQaGateDecision.allow_human_override",
        ),
    ):
        p = tmp_lean / "CnsFormal" / fname
        orig = p.read_text(encoding="utf-8")
        mut = orig.replace(old_tok, new_tok, 1)
        assert mut != orig
        p.write_text(mut, encoding="utf-8")
        mismatches = exporter.check_lean_files(tmp_lean)
        assert mismatches and any("Drift detected" in m for m in mismatches)
        exporter.write_lean_files(tmp_lean)
        assert exporter.check_lean_files(tmp_lean) == []


# ---------------------------------------------------------------------------
# 2. TLA+ 10-Model / 20-Config Discovery & AST CI Ratchets
# ---------------------------------------------------------------------------


def test_tla_10_models_20_configs_and_option_c_ast_ratchets(tmp_path: Path) -> None:
    assert len(run_tlc.KNOWN_TLA_MODULES) == 13
    assert "CnsRemoteCasLease" in run_tlc.KNOWN_TLA_MODULES
    assert "CnsSwarmAutopilotBridge" in run_tlc.KNOWN_TLA_MODULES
    configs = run_tlc.discover_configs(TLA_DIR)
    assert len(configs) == 26
    by_name = {c["config"].name: c["expected"] for c in configs}
    assert by_name["CnsRemoteCasLease_Fixed.cfg"] == "pass"
    assert by_name["CnsRemoteCasLease_Buggy.cfg"] == "fail"

    live_errs: list[str] = []
    check_cns_invariants.check_zero_dep_imports(live_errs)
    check_cns_invariants.check_v190_network_isolation(live_errs)
    check_cns_invariants.check_v190_never_tracked_and_gitignore(live_errs)
    check_cns_invariants.check_v194_governance_and_prefix_ratchets(live_errs)
    assert live_errs == []

    # Export script allowlist covers modules.github_bridge(.bridge) and blocks random modules
    allowed_exp = check_cns_invariants.ALLOWED_SCRIPT_MODULE_IMPORTS["scripts/export_cns_tables_to_lean.py"]
    assert "modules.github_bridge" in allowed_exp
    assert "modules.github_bridge.bridge" in allowed_exp
    assert check_cns_invariants._is_allowed_script_module_import(
        "scripts/export_cns_tables_to_lean.py", "modules.github_bridge.bridge"
    )
    assert check_cns_invariants._is_allowed_script_module_import(
        "scripts/export_cns_tables_to_lean.py", "modules.github_bridge", ["bridge"]
    )
    assert not check_cns_invariants._is_allowed_script_module_import(
        "scripts/export_cns_tables_to_lean.py", "modules.github_bridge", ["other"]
    )

    # All 5 new strictly-offline Option C files enforced in _V194_STRICTLY_OFFLINE_FILES
    expected_offline = (
        "framework/cns_remote_leases.py",
        "framework/cns_plan_gate.py",
        "framework/cns_digest.py",
        "framework/cns_deps.py",
        "framework/cns_cross_repo.py",
    )
    for rel in expected_offline:
        assert rel in check_cns_invariants._V194_STRICTLY_OFFLINE_FILES
        assert rel not in check_cns_invariants._V190_SANCTIONED_NETWORK_FILES
        assert rel not in check_cns_invariants._V190_HOSTNAME_ONLY_SOCKET_FILES

    # Negative check: adding a network import to any of the 5 offline modules triggers ratchet
    fake_repo = tmp_path / "fake_offline_repo"
    (fake_repo / "framework").mkdir(parents=True)
    for rel in expected_offline:
        target = fake_repo / rel
        target.write_text("import socket\n", encoding="utf-8")
    net_errs: list[str] = []
    check_cns_invariants.check_v194_governance_and_prefix_ratchets(net_errs, repo_root=fake_repo)
    for rel in expected_offline:
        assert any(rel in e for e in net_errs), f"Expected offline violation for {rel}"

    # Negative check: tracking plan_qa_receipts.json or related_repos.yaml triggers never-tracked ratchet
    tracked_errs: list[str] = []
    check_cns_invariants.check_v190_never_tracked_and_gitignore(
        tracked_errs,
        repo_root=tmp_path,
        tracked_files=[
            ".eos-local/plan_qa_receipts.json",
            ".eos-local/related_repos.yaml",
        ],
    )
    assert len(tracked_errs) == 2


# ---------------------------------------------------------------------------
# 3. Seeded Hostile Ref/Slug/Symlink/Traversal Fuzzing Across Option C Modules
# ---------------------------------------------------------------------------


def test_chaos_seeded_hostile_refs_slugs_symlinks_and_traversal(tmp_path: Path) -> None:
    rng = random.Random(20261211)

    hostile_segments = [
        "",
        " ",
        "../escape",
        "a/b",
        "a\\b",
        "-opt",
        ".hidden",
        "card.lock",
        "card.",
        "epic@{1}",
        "epic..name",
        "epic//card",
        "epic:card",
        "epic*card",
        "epic?card",
        "epic[0]",
        "epic^1",
        "epic~1",
        "epic\x00null",
        "epic\nline",
        "epic\rret",
        "epic\x1besc",
        "epic\tcard",
        "epic card",
    ]
    for i in range(64):
        seg = rng.choice(hostile_segments)
        mut = (
            seg
            if (
                not seg
                or seg.startswith(("-", "."))
                or seg.endswith((".", ".lock"))
                or ".." in seg
                or "/" in seg
                or seg.strip() != seg
            )
            else f"{seg}_{i}"
        )
        with pytest.raises(cns_remote_leases.RemoteLeaseValidationError):
            cns_remote_leases.lease_ref_for(mut, "S1-01")
        with pytest.raises(cns_remote_leases.RemoteLeaseValidationError):
            cns_remote_leases.lease_ref_for("EPIC_001_TST", mut)
        with pytest.raises(cns_remote_leases.RemoteLeaseValidationError):
            cns_remote_leases.validate_lease_ref(f"refs/heads/{mut}")
        if seg not in ("card.lock", "card."):
            with pytest.raises(cns_remote_leases.RemoteLeaseValidationError):
                cns_remote_leases.validate_remote_name(seg if seg else "-oProxyCommand=evil")

    # Hostile cross-repo refs
    hostile_cross_refs = [
        "",
        "../repo:EPIC_001_TST/S1-01",
        "/abs/repo:EPIC_001_TST/S1-01",
        "~/home:EPIC_001_TST/S1-01",
        "https://github.com/a/b:EPIC_001_TST/S1-01",
        "UpperSlug:EPIC_001_TST/S1-01",
        ".dotslug:EPIC_001_TST/S1-01",
        "slug..two:EPIC_001_TST/S1-01",
        "slug:EPIC_001_TST/../S1-01",
        "slug:EPIC_001_TST/S1-01\x00",
        "slug:EPIC_001_TST/S1-01 ",
        "slug:EPIC_001_TST/S1\\01",
    ]
    for _ in range(48):
        bad_ref = rng.choice(hostile_cross_refs)
        with pytest.raises(cns_cross_repo.CrossRepoError):
            cns_cross_repo.parse_cross_repo_ref(bad_ref)

    # Hostile symlinked spec/playbook & traversal in cns_plan_gate
    repo = _init_git_repo(tmp_path, "plan_chaos_repo")
    outside_secret = tmp_path / "outside_secret.md"
    outside_secret.write_text("# Secret\n", encoding="utf-8")
    specs_dir = repo / "specs"
    specs_dir.mkdir(parents=True, exist_ok=True)
    symlink_spec = specs_dir / "001_SYM_SPEC.md"
    symlink_spec.symlink_to(outside_secret)

    for bad_rel in (
        "../outside_secret.md",
        "/etc/passwd",
        "specs/001_SYM_SPEC.md",
        "specs/../../escape.md",
        "specs/\x00bad.md",
    ):
        with pytest.raises(cns_plan_gate.PlanGateValidationError):
            cns_plan_gate._resolve_confined_repo_file(repo, bad_rel)

    # Locked human override fails closed in cns_plan_gate when lock_even_for_human=True
    real_spec = specs_dir / "002_ABC_REAL_SPEC.md"
    real_spec.write_text("---\ntitle: Real Spec\n---\n\n## Scope\nSafe.\n", encoding="utf-8")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["plan_gate"] = {"enabled": True, "lock_even_for_human": True}
    cfg_data["qa_gate"] = {"enabled": True, "required_planes": ["e2e_holdout"]}
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    with pytest.raises(cns_plan_gate.PlanGatePermissionError) as exc_info:
        cns_plan_gate.approve_plan_gate(
            repo,
            spec_paths=["specs/002_ABC_REAL_SPEC.md"],
            actor="owner",
            actor_kind="human",
            override=True,
            override_reason="attempt bypass",
        )
    assert exc_info.value.code == "locked_even_for_human"
    res_plan = cns_plan_gate.check_plan_gate(
        repo,
        spec_paths=["specs/002_ABC_REAL_SPEC.md"],
    )
    assert res_plan["ok"] is False
    assert res_plan["exit_code"] == cns_plan_gate.EXIT_AWAITING_APPROVAL

    # Symlinked registry in cns_cross_repo fails closed
    real_reg = tmp_path / "real_repos.json"
    real_reg.write_text(json.dumps({"repos": {"demo": str(repo)}}), encoding="utf-8")
    sym_reg = tmp_path / "sym_repos.json"
    sym_reg.symlink_to(real_reg)
    reg_info = cns_cross_repo.load_user_repo_registry(registry_path=sym_reg)
    assert reg_info["ok"] is False
    assert reg_info["errors"]
    assert reg_info["repos"] == {}

    # Hostile symlinked manifest & deprecated package in cns_deps
    deps_repo = tmp_path / "deps_chaos_repo"
    deps_repo.mkdir(parents=True, exist_ok=True)
    outside_req = tmp_path / "outside_req.txt"
    outside_req.write_text("requests==2.32.3\n", encoding="utf-8")
    (deps_repo / "requirements.txt").symlink_to(outside_req)
    (deps_repo / "pyproject.toml").write_text(
        '[project]\nname = "chaos"\nversion = "0.1.0"\ndependencies = ["google-generativeai>=0.8.0"]\n',
        encoding="utf-8",
    )
    (deps_repo / "package.json").write_text("{malformed json", encoding="utf-8")
    dep_rep = cns_deps.check_repo_dependencies(deps_repo, check_installed_python=False)
    assert dep_rep["offline"] is True
    assert "requirements.txt" not in dep_rep["manifests"]
    assert all(d.get("name") != "requests" for d in dep_rep["dependencies"])
    kinds = {f.get("kind") for f in dep_rep["findings"]}
    assert "banned_package" in kinds
    assert any(f.get("package") == "google-generativeai" and f.get("replacement") == "google-genai" for f in dep_rep["findings"])
    assert any("Failed to parse package.json" in w for w in dep_rep["warnings"])


# ---------------------------------------------------------------------------
# 4. Seeded Approved-Base Policy Weakening Attempts in cns_proof
# ---------------------------------------------------------------------------


def test_chaos_seeded_approved_base_policy_weakening_attempts(tmp_path: Path) -> None:
    rng = random.Random(20261211)
    base_cfg_patch = {
        "security": {
            "require_signed_commits": False,
            "protected_paths": ["eos/**", ".github/**", "vault/**"],
        },
        "holdout": {"paths": ["holdouts/**"]},
        "pr_proof": {
            "strict_scope": True,
            "require_verified": True,
            "require_cross_model": True,
            "require_head_match": True,
            "require_signed_commits": False,
            "allow_unlinked_prs": False,
            "allowed_unowned_globs": ["docs/**"],
            "max_changed_files": 4,
            "max_changed_lines": 40,
        },
        "skeptic": {
            "require_different_agent": True,
            "require_different_model_family": True,
            "require_fresh_evidence": True,
            "enforce_cross_model_attestation": True,
            "allow_mandated_orchestrator_override": False,
        },
    }
    repo = _init_git_repo(tmp_path, "base_weaken_repo", extra_cfg=base_cfg_patch)
    (repo / "vault").mkdir(parents=True, exist_ok=True)
    (repo / "vault" / "secret.txt").write_text("v1\n", encoding="utf-8")
    (repo / "holdouts").mkdir(parents=True, exist_ok=True)
    (repo / "holdouts" / "cases.json").write_text("[]\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "Add vault and holdouts")

    base_cfg = cns_config.yaml_safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    base_proof_cfg = cns_proof.load_pr_proof_config(base_cfg, repo_root=repo)
    base_sk_cfg = cns_config.load_skeptic_config(base_cfg)

    for trial in range(25):
        cand_cfg = json.loads(json.dumps(base_cfg))
        cand_proof = dict(base_proof_cfg)
        cand_sk = dict(base_sk_cfg)

        mutation = rng.choice(
            [
                "drop_protected",
                "empty_protected",
                "drop_holdout",
                "weaken_pr_bool",
                "allow_unlinked",
                "widen_globs",
                "raise_file_cap",
                "remove_line_cap",
                "weaken_skeptic",
                "enable_mandated_override",
            ]
        )
        if mutation == "drop_protected":
            cand_cfg["security"]["protected_paths"] = ["eos/**"]
        elif mutation == "empty_protected":
            cand_cfg["security"]["protected_paths"] = []
        elif mutation == "drop_holdout":
            cand_cfg["holdout"]["paths"] = []
        elif mutation == "weaken_pr_bool":
            key = rng.choice(["strict_scope", "require_verified", "require_cross_model", "require_head_match"])
            cand_proof[key] = False
        elif mutation == "allow_unlinked":
            cand_proof["allow_unlinked_prs"] = True
        elif mutation == "widen_globs":
            cand_proof["allowed_unowned_globs"] = ["docs/**", "vault/**"]
        elif mutation == "raise_file_cap":
            cand_proof["max_changed_files"] = rng.randint(5, 500)
        elif mutation == "remove_line_cap":
            cand_proof["max_changed_lines"] = None
        elif mutation == "weaken_skeptic":
            sk_key = rng.choice(
                [
                    "require_different_agent",
                    "require_different_model_family",
                    "require_fresh_evidence",
                    "enforce_cross_model_attestation",
                ]
            )
            cand_sk[sk_key] = False
        elif mutation == "enable_mandated_override":
            cand_sk["allow_mandated_orchestrator_override"] = True

        merged = cns_proof._merge_approved_base_policy(
            repo,
            candidate_cfg=cand_cfg,
            cand_proof_cfg=cand_proof,
            cand_sk_cfg=cand_sk,
            base_cfg=base_cfg,
        )
        assert merged["weakening_detected"] is True, f"Trial {trial} ({mutation}) failed to flag weakening"
        assert merged["weakening_findings"]
        assert "vault/**" in merged["effective_protected_paths"]
        assert "holdouts/**" in merged["holdout_paths"]
        assert merged["proof_cfg"]["strict_scope"] is True
        assert merged["proof_cfg"]["require_verified"] is True
        assert merged["proof_cfg"]["require_cross_model"] is True
        assert merged["proof_cfg"]["require_head_match"] is True
        assert merged["proof_cfg"]["allow_unlinked_prs"] is False
        assert "vault/**" not in merged["proof_cfg"]["allowed_unowned_globs"]
        assert merged["proof_cfg"]["max_changed_files"] == 4
        assert merged["proof_cfg"]["max_changed_lines"] == 40
        assert merged["sk_cfg"]["require_different_agent"] is True
        assert merged["sk_cfg"]["require_different_model_family"] is True
        assert merged["sk_cfg"]["require_fresh_evidence"] is True
        assert merged["sk_cfg"]["enforce_cross_model_attestation"] is True
        assert merged["sk_cfg"]["allow_mandated_orchestrator_override"] is False
