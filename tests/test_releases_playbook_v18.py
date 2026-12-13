"""Tests for EOS v1.8.0 S2-04: Consumer Release Playbook (`init-playbook` & HEAD-pinned `gate-check`)."""
from __future__ import annotations

import ast
import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
MODULES_RELEASES = ROOT / "modules" / "releases"

for _p in (FRAMEWORK, SCRIPTS, MODULES_RELEASES):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_config  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402
import releases as rel_mod  # noqa: E402


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _run_py(
    repo: Path,
    *args: str,
    ok: bool = True,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PORTABLE_EOS_CONFIG", "EXAMPLE_EOS_CONFIG", "CNS_TRUSTED_RUNTIME")
    }
    if extra_env:
        env.update(extra_env)
    res = subprocess.run([sys.executable, *args], cwd=repo, capture_output=True, text=True, env=env)
    if ok:
        assert res.returncode == 0, res.stdout + res.stderr
    return res


def _init_git_releases_repo(tmp_path: Path, name: str) -> tuple[Path, str]:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text("__pycache__/\n*.py[cod]\n.cns-local/\n.eos-local/\n.cns-board/\n.eos-board/\n", encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("def version():\n    return '1.0.0'\n", encoding="utf-8")
    installer.install(repo, modules=("releases",))
    ep_rel = "specs/EPIC_001_REL"
    _run_py(repo, "cns/epic.py", "init", "--epic", ep_rel, "--id", "EPIC_001_REL", "--title", "Release Epic")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init releases repo")
    return repo, ep_rel


def _create_verified_rel_card(
    repo: Path,
    ep_rel: str,
    card_id: str = "REL-01",
    *,
    rollback_plan: str | None = "Revert tag v1.0.0 to v0.9.0",
    writer_family: str = "claude",
    auditor_family: str = "gemini",
    agent: str = "claude-dev",
    skeptic_by: str = "gemini-verifier",
    commit: bool = True,
) -> Path:
    ep = epic_mod.load_epic(repo / ep_rel)
    extra_meta: dict[str, object] = {
        "release_tag": "v1.0.0",
        "previous_tag": "v0.9.0",
        "release_gates": ["ci_green", "formal_qa"],
        "writer_model_family": writer_family,
    }
    if rollback_plan is not None:
        extra_meta["rollback_plan"] = rollback_plan

    cpath = epic_mod.new_card(
        ep,
        card_id,
        "Release v1.0.0",
        "REL",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified release",
        extra_meta=extra_meta,
    )
    epic_mod.claim_card(ep, card_id, agent=agent)
    epic_mod.run_card_verification(ep, card_id, [sys.executable, "-c", "print('release_qa_ok')"], agent=agent)
    epic_mod.release_card(
        ep,
        card_id,
        status="done",
        agent=agent,
        note="Verified and ready for release",
        skeptic_by=skeptic_by,
        auditor_model_family=auditor_family,
    )
    if commit:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", f"verify and commit {card_id}")
    return cpath


# ---------------------------------------------------------------------------
# 1. Pure 64-State Formal QA Release Gate Matrix
# ---------------------------------------------------------------------------


def test_evaluate_release_formal_qa_gate_all_64_states() -> None:
    seen_decisions: set[str] = set()
    allow_count = 0

    for deps, rollback, tree, sha_ok, head_ok, cm_ok in itertools.product((False, True), repeat=6):
        decision = rel_mod.evaluate_release_formal_qa_gate(deps, rollback, tree, sha_ok, head_ok, cm_ok)
        assert decision in rel_mod.RELEASE_FORMAL_QA_GATE_DECISIONS
        seen_decisions.add(decision)

        if deps and rollback and tree and sha_ok and head_ok and cm_ok:
            assert decision == "allow_release"
            allow_count += 1
        elif not deps:
            assert decision == "deny_open_blockers_or_bugs"
        elif not rollback:
            assert decision == "deny_missing_rollback_plan"
        elif not tree:
            assert decision == "deny_dirty_working_tree"
        elif not sha_ok:
            assert decision == "deny_invalid_or_missing_receipt"
        elif not head_ok:
            assert decision == "deny_post_verification_head_drift"
        else:
            assert decision == "deny_missing_cross_model_signoff"

    assert allow_count == 1
    assert seen_decisions == set(rel_mod.RELEASE_FORMAL_QA_GATE_DECISIONS)


# ---------------------------------------------------------------------------
# 2. init-playbook Profiles, Atomic Merge & Symlink Rejection
# ---------------------------------------------------------------------------


def test_init_playbook_profiles_merge_and_symlink_rejection(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, _ep_rel = _init_git_releases_repo(tmp_path, "pb_init")
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    original_cfg_text = cfg_path.read_text(encoding="utf-8")

    # Preview without --write leaves cns_repo_config.yaml untouched.
    preview_min = json.loads(
        _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "minimal", "--json").stdout
    )
    assert preview_min["profile"] == "minimal"
    assert preview_min["written"] is False
    assert preview_min["release_playbook"]["require_clean_tree"] is True
    assert preview_min["release_playbook"]["require_head_pinned_receipts"] is True
    assert preview_min["release_playbook"]["formal_qa"]["enabled"] is False
    assert preview_min["release_playbook"]["formal_qa"]["tier"] == "none"
    assert cfg_path.read_text(encoding="utf-8") == original_cfg_text

    # --profile standard --write atomically merges while preserving existing modules:.
    std_res = json.loads(
        _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "standard", "--write", "--json").stdout
    )
    assert std_res["written"] is True
    assert std_res["release_playbook"]["formal_qa"] == {
        "enabled": True,
        "tier": "standard",
        "require_cross_model_verifier": False,
        "commands": [],
    }
    loaded_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert "releases" in loaded_cfg["modules"]
    assert loaded_cfg["release_playbook"]["profile"] == "standard"

    # --profile high-assurance --write enables cross-model + visual QA.
    ha_res = json.loads(
        _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "high-assurance", "--write", "--json").stdout
    )
    assert ha_res["profile"] == "high_assurance"
    assert ha_res["release_playbook"]["formal_qa"] == {
        "enabled": True,
        "tier": "high_assurance",
        "require_cross_model_verifier": True,
        "commands": [],
    }
    assert ha_res["release_playbook"]["visual_qa"] == {"enabled": True}
    assert ha_res["release_playbook"]["i18n_sync"] == {"enabled": False}

    # Invalid profile rejected cleanly.
    bad_prof = _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "bogus", ok=False)
    assert bad_prof.returncode != 0

    # Symlink rejection (both target symlink and parent directory symlink).
    outside_target = tmp_path / "outside_config.yaml"
    outside_target.write_text("do_not_overwrite: true\n", encoding="utf-8")
    cfg_path.unlink()
    cfg_path.symlink_to(outside_target)
    with pytest.raises(epic_mod.CnsError, match="symlink"):
        rel_mod.init_release_playbook(repo, profile="standard", write=True)
    assert outside_target.read_text(encoding="utf-8") == "do_not_overwrite: true\n"

    # Dangling symlink rejected as well.
    cfg_path.unlink()
    cfg_path.symlink_to(tmp_path / "nonexistent_target.yaml")
    with pytest.raises(epic_mod.CnsError, match="symlink"):
        rel_mod.init_release_playbook(repo, profile="minimal", write=True)


# ---------------------------------------------------------------------------
# 3. HEAD-Pinned gate-check Enforcement & Master Policy Monotonic Locks
# ---------------------------------------------------------------------------


def test_rel_gate_check_fresh_pass_and_all_failure_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cns_config.clear_module_hook_cache()
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(tmp_path / "absent_master_policy.yaml"))
    repo, ep_rel = _init_git_releases_repo(tmp_path, "rel_gates_v18")

    # Enable high-assurance playbook via CLI.
    _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "high-assurance", "--write")
    _git(repo, "add", "cns/cns_repo_config.yaml")
    _git(repo, "commit", "-qm", "enable high-assurance release_playbook")

    # 1. Clean verified HEAD with distinct cross-model Writer != Auditor passes!
    _create_verified_rel_card(
        repo,
        ep_rel,
        "REL-01",
        writer_family="claude",
        auditor_family="gemini",
    )
    ok_cli = json.loads(
        _run_py(repo, "cns/epic.py", "rel", "gate-check", "--epic", ep_rel, "--card", "REL-01", "--json").stdout
    )
    assert ok_cli["ready"] is True
    assert ok_cli["gate_decision"] == "allow_release"
    assert all(ok_cli["gates"].values())

    # Auto-discovery without --epic or --card also finds REL-01 and passes.
    auto_cli = json.loads(_run_py(repo, "cns/epic.py", "rel", "gate-check", "--json").stdout)
    assert auto_cli["ready"] is True
    assert auto_cli["id"] == "REL-01"

    # 2. Dirty working tree fails closed with deny_dirty_working_tree.
    (repo / "src" / "app.py").write_text("def version():\n    return 'dirty'\n", encoding="utf-8")
    dirty_cli = _run_py(repo, "cns/epic.py", "rel", "gate-check", "--epic", ep_rel, "--json", ok=False)
    assert dirty_cli.returncode == 1
    dirty_payload = json.loads(dirty_cli.stdout)
    assert dirty_payload["ready"] is False
    assert dirty_payload["gate_decision"] == "deny_dirty_working_tree"

    # 3. Post-verification HEAD drift fails closed with deny_post_verification_head_drift.
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "post-verify drift on src/app.py")
    drift_res = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert drift_res["ready"] is False
    assert drift_res["gate_decision"] == "deny_post_verification_head_drift"

    # 4. Tampered receipt fails closed with deny_invalid_or_missing_receipt.
    rec_path = repo / ep_rel / "evidence" / "verify-REL-01.log"
    orig_rec = rec_path.read_text(encoding="utf-8")
    rec_path.write_text(orig_rec + "\ntampered\n", encoding="utf-8")
    _git(repo, "add", str(rec_path.relative_to(repo)))
    _git(repo, "commit", "-qm", "tamper receipt")
    tamper_res = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert tamper_res["ready"] is False
    assert tamper_res["gate_decision"] == "deny_invalid_or_missing_receipt"

    # 5. Missing rollback_plan fails closed with deny_missing_rollback_plan.
    _create_verified_rel_card(repo, ep_rel, "REL-02", rollback_plan=None)
    no_rb = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-02")
    assert no_rb["ready"] is False
    assert no_rb["gate_decision"] == "deny_missing_rollback_plan"

    # 6. Open P0 bug blocks release with deny_open_blockers_or_bugs.
    _run_py(repo, "cns/epic.py", "new", "BUG-01", "--epic", ep_rel, "--title", "Critical crash", "--stage", "BUG", "--severity", "P0")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add open P0 bug")
    bug_block = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert bug_block["ready"] is False
    assert bug_block["gate_decision"] == "deny_open_blockers_or_bugs"


def test_cross_model_enforcement_and_master_policy_monotonic_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cns_config.clear_module_hook_cache()
    mp_absent = tmp_path / "absent_mp.yaml"
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(mp_absent))
    repo, ep_rel = _init_git_releases_repo(tmp_path, "rel_master_lock")

    # Standard profile does NOT require cross-model verifier by default.
    _run_py(repo, "cns/epic.py", "rel", "init-playbook", "--profile", "standard", "--write")
    _git(repo, "add", "cns/cns_repo_config.yaml")
    _git(repo, "commit", "-qm", "enable standard release_playbook")

    _create_verified_rel_card(
        repo,
        ep_rel,
        "REL-01",
        writer_family="claude",
        auditor_family="claude",
        agent="claude-writer",
        skeptic_by="claude-auditor",
    )

    # Passes under standard profile without master lock.
    std_ok = rel_mod.run_release_gate_check(repo, epic_path=ep_rel, card_id="REL-01")
    assert std_ok["ready"] is True
    assert std_ok["gate_decision"] == "allow_release"

    # Master policy locking skeptic.require_different_model_family=true forces denial even with require_cross_model=False!
    mp_file = tmp_path / "master_policy.yaml"
    mp_file.write_text("skeptic:\n  require_different_model_family: true\n", encoding="utf-8")
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(mp_file))

    locked_fail = rel_mod.run_release_gate_check(
        repo, epic_path=ep_rel, card_id="REL-01", require_cross_model=False
    )
    assert locked_fail["ready"] is False
    assert locked_fail["gate_decision"] == "deny_missing_cross_model_signoff"

    # CLI subprocess also respects CNS_MASTER_POLICY_PATH lock and exits non-zero.
    cli_locked = _run_py(
        repo,
        "cns/epic.py",
        "rel",
        "gate-check",
        "--epic",
        ep_rel,
        "--card",
        "REL-01",
        "--json",
        ok=False,
        extra_env={"CNS_MASTER_POLICY_PATH": str(mp_file)},
    )
    assert cli_locked.returncode == 1
    assert json.loads(cli_locked.stdout)["gate_decision"] == "deny_missing_cross_model_signoff"

    # Master policy locking clean tree + head-pinned receipts cannot be weakened by repo config.
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_data["release_playbook"]["require_clean_tree"] = False
    cfg_data["release_playbook"]["require_head_pinned_receipts"] = False
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    mp_file.write_text(
        "release_playbook:\n  require_clean_tree: true\n  require_head_pinned_receipts: true\n",
        encoding="utf-8",
    )
    pb_eff = rel_mod.load_release_playbook_config(repo)
    assert pb_eff["require_clean_tree"] is True
    assert pb_eff["require_head_pinned_receipts"] is True


def test_releases_validate_rejects_malformed_playbook_and_hooks_exports(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_git_releases_repo(tmp_path, "rel_validate_pb")
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_data["release_playbook"] = {"profile": "unknown_tier"}
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    bad_val = _run_py(repo, "cns/epic.py", "validate", "--epic", ep_rel, ok=False)
    assert bad_val.returncode != 0
    assert "Unsupported release_playbook profile" in bad_val.stdout + bad_val.stderr

    # hooks.py exposes the new v1.8.0 helpers cleanly and releases.py uses ZERO private cns_proof helpers.
    hooks_mod = dict(cns_config.module_hooks_by_name(config={"modules": ["releases"]}))["releases"]
    assert hasattr(hooks_mod, "evaluate_release_formal_qa_gate")
    assert hasattr(hooks_mod, "init_release_playbook")
    assert hasattr(hooks_mod, "run_release_gate_check")

    src = (MODULES_RELEASES / "releases.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "cns_proof":
            assert not node.attr.startswith("_"), f"Private cns_proof helper accessed: cns_proof.{node.attr}"
        if isinstance(node, ast.ImportFrom) and node.module == "cns_proof":
            for alias in node.names:
                assert not alias.name.startswith("_"), f"Private cns_proof helper imported: {alias.name}"


def test_releases_site_snapshot_exclude_private_filters_private_epics_and_cards(tmp_path: Path) -> None:
    cns_config.clear_module_hook_cache()
    repo, ep_rel = _init_git_releases_repo(tmp_path, "rel_priv_snap")
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cfg_data["streams"] = [
        {"id": "epics", "kind": "epics_dir", "path": "specs"},
        {"id": "priv_vault", "kind": "epics_dir", "path": ".eos-local/streams/priv_vault", "private": True},
    ]
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    # Add a public release card + a visibility: private SEV0 incident card in the public epic
    pub_ep_name = Path(ep_rel).name
    pub_work = repo / ep_rel / "_cns" / "work"
    (pub_work / "PRIV-DONE.md").write_text(
        "---\nid: PRIV-DONE\ntitle: \"PRIVATE_DONE_DEP\"\nstage: S1\nvisibility: private\nstatus: done\n---\n\n# PRIV-DONE\n",
        encoding="utf-8",
    )
    (pub_work / "PRIV-OPEN.md").write_text(
        "---\nid: PRIV-OPEN\ntitle: \"PRIVATE_OPEN_DEP\"\nstage: S1\nvisibility: private\nstatus: todo\n---\n\n# PRIV-OPEN\n",
        encoding="utf-8",
    )
    (pub_work / "REL-01.md").write_text(
        f"---\nid: REL-01\ntitle: \"Public Release 1.0\"\nstage: S1\nkind: release\nstatus: todo\nrollback_plan: \"Revert tag\"\ndepends_on:\n  - {pub_ep_name}/PRIV-DONE\n---\n\n# REL-01\n",
        encoding="utf-8",
    )
    (pub_work / "REL-02.md").write_text(
        f"---\nid: REL-02\ntitle: \"Public Release With Private Deps\"\nstage: S1\nkind: release\nstatus: todo\nrollback_plan: \"Revert tag\"\ndepends_on:\n  - {pub_ep_name}/PRIV-OPEN\n  - EPIC_900_PRV/INC-77\n---\n\n# REL-02\n",
        encoding="utf-8",
    )
    (pub_work / "INC-99.md").write_text(
        "---\nid: INC-99\ntitle: \"PRIVATE_CARD_INCIDENT_SECRET\"\nstage: S1\nkind: incident\nincident_severity: SEV0\nvisibility: private\nstatus: todo\n---\n\n# INC-99\n",
        encoding="utf-8",
    )

    # Add a private-stream epic with a SEV0 incident card
    priv_ep = repo / ".eos-local" / "streams" / "priv_vault" / "EPIC_900_PRV"
    _run_py(repo, "cns/epic.py", "init", "--epic", str(priv_ep), "--id", "EPIC_900_PRV", "--title", "Private Vault")
    (priv_ep / "_cns" / "work" / "INC-77.md").write_text(
        "---\nid: INC-77\ntitle: \"PRIVATE_EPIC_INCIDENT_SECRET\"\nstage: S1\nkind: incident\nincident_severity: SEV0\nstatus: todo\n---\n\n# INC-77\n",
        encoding="utf-8",
    )

    # Add a specs/ epic whose EPIC.md itself sets visibility: private with an open P0 bug
    priv_meta_ep = repo / "specs" / "EPIC_901_SEC"
    _run_py(repo, "cns/epic.py", "init", "--epic", str(priv_meta_ep), "--id", "EPIC_901_SEC", "--title", "Secret Epic")
    ep_md = priv_meta_ep / "_cns" / "EPIC.md"
    ep_md.write_text(
        ep_md.read_text(encoding="utf-8").replace("status: active", "status: active\nvisibility: private"),
        encoding="utf-8",
    )
    (priv_meta_ep / "_cns" / "work" / "BUG-88.md").write_text(
        "---\nid: BUG-88\ntitle: \"PRIVATE_META_EPIC_P0_BUG\"\nstage: S1\nkind: bug\nseverity: P0\nstatus: todo\n---\n\n# BUG-88\n",
        encoding="utf-8",
    )

    from modules.releases import releases as releases_mod  # noqa: PLC0415

    snap_all = releases_mod.site_snapshot(repo, exclude_private=False)
    all_inc_ids = {item["id"] for item in snap_all["incidents"]}
    assert "INC-99" in all_inc_ids and "INC-77" in all_inc_ids
    rel_all = next(r for r in snap_all["releases"] if r.get("id") == "REL-01")
    all_blockers_blob = " | ".join(rel_all.get("blockers") or [])
    assert "INC-99" in all_blockers_blob
    assert "EPIC_901_SEC/BUG-88" in all_blockers_blob

    snap_pub = releases_mod.site_snapshot(repo, exclude_private=True)
    pub_inc_ids = {item["id"] for item in snap_pub["incidents"]}
    assert "INC-99" not in pub_inc_ids
    assert "INC-77" not in pub_inc_ids
    rel_pub = next(r for r in snap_pub["releases"] if r.get("id") == "REL-01")
    pub_blockers_blob = " | ".join(rel_pub.get("blockers") or [])
    assert "INC-99" not in pub_blockers_blob
    assert "INC-77" not in pub_blockers_blob
    assert "BUG-88" not in pub_blockers_blob
    assert "EPIC_901_SEC" not in pub_blockers_blob
    assert "EPIC_900_PRV" not in pub_blockers_blob
    assert "PRIV-DONE" not in pub_blockers_blob
    assert rel_pub["ready"] is True

    rel2_pub = next(r for r in snap_pub["releases"] if r.get("id") == "REL-02")
    rel2_blob = " | ".join(rel2_pub.get("blockers") or [])
    assert rel2_pub["ready"] is False
    assert "unresolved depends_on (private)" in rel2_blob
    assert "PRIV-OPEN" not in rel2_blob
    assert "EPIC_900_PRV" not in rel2_blob
    assert "INC-77" not in rel2_blob
