"""Regression tests for BUG-005 / D-20261213-04: technical_writer evidence scope & L1/L2 vs L3 persona envelope."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_blueprints  # noqa: E402
import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_mandates  # noqa: E402
import cns_proof  # noqa: E402
import cns_security  # noqa: E402
import epic as epic_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_SESSION_ID", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    cns_mandates.clear_governance_cache()
    epic_mod.clear_path_caches()
    return fake_home


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(
    tmp_path: Path,
    name: str = "ap2_persona_repo",
    *,
    tier: str = "L1",
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Owner")
    _git(repo, "config", "user.email", "owner@example.com")
    (repo / ".gitignore").write_text(
        "\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "repo_id: ap2-persona-test\nworktree:\n  enabled: false\n",
        encoding="utf-8",
    )
    (repo / "cns" / "mandates.yaml").write_text(
        f"schema_version: 1\nenforcement_mode: enforced\nself_improvement_tier: {tier}\nrules: []\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_DOC"
    epic_mod.init_epic(ep_dir, "EPIC_001_DOC", "Docs & Evidence Epic", scope="Persona envelope tests")
    _git(repo, "add", ".gitignore", "cns", "specs")
    _git(repo, "commit", "-m", "init repo")
    return repo, ep_dir


def test_technical_writer_template_includes_evidence_and_reports_and_blocks_cns_meta(tmp_path: Path) -> None:
    tw = cns_blueprints.load_persona_template("technical_writer")
    assert tw["can_edit_code"] is False
    for expected_pat in (
        "docs/**",
        "README.md",
        "QUICKSTART.md",
        "CHANGELOG.md",
        "docs/i18n/**",
        "specs/**/evidence/**",
        "specs/**/reports/**",
    ):
        assert expected_pat in tw["allowed_write_paths"], expected_pat

    repo, _ep = _init_repo(tmp_path, "tw_scope_repo")
    awp = tw["allowed_write_paths"]

    for ok_path in (
        "docs/GUIDE.md",
        "docs/000_INDEX.md",
        "docs/i18n/fr/README.md",
        "README.md",
        "QUICKSTART.md",
        "CHANGELOG.md",
        "specs/EPIC_045_AP2/evidence/EMPIRICAL_TRIAL_REPORT.md",
        "specs/EPIC_045_AP2/evidence/nested/TRACE.md",
        "specs/evidence/NOTE.md",
        "specs/EPIC_045_AP2/reports/AUDIT_REPORT.md",
    ):
        assert cns_security.is_safe_non_code_path(ok_path, allowed_write_paths=awp, repo_root=repo) is True, ok_path

    for bad_path in (
        "specs/EPIC_045_AP2/_cns/evidence/REPORT.md",
        "specs/EPIC_045_AP2/_eos/reports/REPORT.md",
        "specs/EPIC_045_AP2/_cns/work/BUG-005.md",
        "specs/EPIC_045_AP2/_eos/DECISIONS.md",
        "specs/EPIC_045_AP2/001_SPEC.md",
        "specs/EPIC_045_AP2/evidence/helper.py",
        "specs/EPIC_045_AP2/reports/run.sh",
        "SECURITY.md",
        "cns/mandates.yaml",
        "cns/constitution.yaml",
    ):
        assert cns_security.is_safe_non_code_path(bad_path, allowed_write_paths=awp, repo_root=repo) is False, bad_path


def test_is_persona_non_code_deliverable_path_and_envelope_unit(tmp_path: Path) -> None:
    repo, _ep = _init_repo(tmp_path, "unit_env_repo", tier="L1")

    assert cns_mandates.classify_artifact_path("mandates.yaml", repo_root=repo) == "L4"
    assert cns_mandates.classify_artifact_path("cns/mandates.yaml", repo_root=repo) == "L4"
    assert cns_mandates.classify_artifact_path("constitution.yaml", repo_root=repo) == "L0"

    for ok_path in (
        "docs/GUIDE.md",
        "docs/000_INDEX.md",
        "README.md",
        "QUICKSTART.md",
        "CHANGELOG.md",
        "specs/EPIC_045_AP2/evidence/REPORT.md",
        "specs/evidence/REPORT.md",
        "specs/EPIC_045_AP2/reports/SUMMARY.md",
    ):
        assert cns_mandates.is_persona_non_code_deliverable_path(ok_path, repo_root=repo) is True, ok_path

    for locked_path in (
        "_cns/STATE.md",
        "_eos/EPIC.md",
        "specs/EPIC_045_AP2/_cns/work/BUG-005.md",
        "specs/EPIC_045_AP2/_eos/work/S1-01.md",
        "specs/EPIC_045_AP2/_cns/evidence/REPORT.md",
        "specs/EPIC_045_AP2/001_SPEC.md",
        "specs/EPIC_045_AP2/000_000_AP2_MASTER_ORCHESTRATION.md",
        "specs/001_STANDALONE.md",
        "cns/mandates.yaml",
        "eos/mandates.yaml",
        "mandates.yaml",
        "cns/constitution.yaml",
        "eos/constitution.yaml",
        "constitution.yaml",
        "AGENTS.md",
        ".github/workflows/ci.yml",
    ):
        assert cns_mandates.is_persona_non_code_deliverable_path(locked_path, repo_root=repo) is False, locked_path

    # Without authorized_non_code_paths, docs/** and specs/**/evidence/** remain L3-blocked under L1
    unauth = cns_mandates.check_change_against_envelope(
        repo,
        paths=["docs/GUIDE.md", "specs/EPIC_045_AP2/evidence/REPORT.md"],
        actor_tier="L1",
        target_layer="L1",
    )
    assert unauth["allowed"] is False
    assert unauth["gate_decision"] == "deny_exceeds_actor_tier"

    # With authorized_non_code_paths, bounded deliverables succeed under L1/L2
    auth = cns_mandates.check_change_against_envelope(
        repo,
        paths=["docs/GUIDE.md", "README.md", "specs/EPIC_045_AP2/evidence/REPORT.md"],
        actor_tier="L1",
        target_layer="L1",
        authorized_non_code_paths=["docs/GUIDE.md", "README.md", "specs/EPIC_045_AP2/evidence/REPORT.md"],
    )
    assert auth["allowed"] is True
    assert auth["gate_decision"] == "allow_bounded_mutation"

    # Even if caller passes locked paths inside authorized_non_code_paths, defense-in-depth rejects them
    for evil_path in (
        "specs/EPIC_045_AP2/_cns/work/BUG-005.md",
        "specs/EPIC_045_AP2/001_SPEC.md",
        "cns/mandates.yaml",
        "cns/constitution.yaml",
    ):
        spoof = cns_mandates.check_change_against_envelope(
            repo,
            paths=[evil_path],
            actor_tier="L1",
            target_layer="L1",
            authorized_non_code_paths=[evil_path],
        )
        assert spoof["allowed"] is False, evil_path

    # L0_frozen / shadow / self_promotion / widening remain blocked even for authorized docs
    assert cns_mandates.check_change_against_envelope(
        repo,
        paths=["docs/GUIDE.md"],
        actor_tier="L0",
        target_layer="L1",
        authorized_non_code_paths=["docs/GUIDE.md"],
    )["gate_decision"] == "deny_frozen_tier"
    assert cns_mandates.check_change_against_envelope(
        repo,
        paths=["docs/GUIDE.md"],
        actor_tier="L1",
        target_layer="L1",
        is_widening=True,
        authorized_non_code_paths=["docs/GUIDE.md"],
    )["gate_decision"] == "deny_agent_self_widening"


@pytest.mark.parametrize("tier", ["L1", "L2"])
def test_autonomous_non_code_persona_claim_under_l1_and_l2_governance(tmp_path: Path, tier: str) -> None:
    repo, ep_dir = _init_repo(tmp_path, f"claim_{tier}_repo", tier=tier)
    cns_blueprints.enable_persona_template(repo, "technical_writer")
    cns_blueprints.enable_persona_template(repo, "product_designer")
    cns_config._CONFIG = None
    cns_mandates.clear_governance_cache()
    ep = epic_mod.load_epic(ep_dir)

    def _mk(cid: str, owns: list[str], *, persona: str | None = None, auto_dispatch: bool = False) -> None:
        extra: dict[str, object] = {}
        if persona is not None:
            extra["persona"] = persona
        if auto_dispatch:
            extra["auto_dispatch"] = True
        epic_mod.new_card(
            ep,
            cid,
            f"Card {cid}",
            "S1",
            owns_paths=owns,
            scope="Bounded deliverable",
            acceptance="- [x] Verified",
            extra_meta=extra or None,
        )

    # 1. technical_writer claims docs/**, README.md, QUICKSTART.md, specs/**/evidence/**, specs/**/reports/** autonomously
    _mk(
        "S1-TW-OK",
        [
            "docs/GUIDE.md",
            "docs/000_INDEX.md",
            "README.md",
            "QUICKSTART.md",
            "specs/EPIC_001_DOC/evidence/EMPIRICAL_TRIAL_REPORT.md",
            "specs/EPIC_001_DOC/reports/SUMMARY.md",
        ],
        persona="technical_writer",
        auto_dispatch=True,
    )
    epic_mod.claim_card(ep, "S1-TW-OK", agent="technical_writer-1", autonomous=True)
    assert epic_mod.load_cards(ep)[0]["S1-TW-OK"].opt("agent") == "technical_writer-1"

    # 2. Agent handle matching technical_writer without explicit card persona also succeeds for declared owns_paths
    _mk("S1-TW-AGENT", ["docs/API.md", "specs/EPIC_001_DOC/evidence/API_TRACE.md"])
    epic_mod.claim_card(ep, "S1-TW-AGENT", agent="technical_writer-2", autonomous=True)
    assert epic_mod.load_cards(ep)[0]["S1-TW-AGENT"].opt("agent") == "technical_writer-2"

    # 3. product_designer claims docs/** + specs/**/reports/** autonomously
    _mk(
        "S1-PD-OK",
        ["docs/DESIGN.md", "specs/EPIC_001_DOC/reports/DESIGN_AUDIT.md"],
        persona="product_designer",
    )
    epic_mod.claim_card(ep, "S1-PD-OK", agent="product_designer-1", autonomous=True)
    assert epic_mod.load_cards(ep)[0]["S1-PD-OK"].opt("agent") == "product_designer-1"

    # 4. _cns/**, _eos/**, mandates.yaml, constitution.yaml, and 0*.md epic specs stay strictly blocked
    for cid, bad_owns, persona_slug, agent_name in (
        ("S1-BLK-CNS", ["specs/EPIC_001_DOC/_cns/work/S1-01.md"], "product_designer", "product_designer-2"),
        ("S1-BLK-EOS", ["specs/EPIC_001_DOC/_eos/EPIC.md"], "product_designer", "product_designer-2"),
        ("S1-BLK-MAND", ["cns/mandates.yaml"], "technical_writer", "technical_writer-3"),
        ("S1-BLK-CONST", ["cns/constitution.yaml"], "technical_writer", "technical_writer-3"),
        ("S1-BLK-SPEC0", ["specs/EPIC_001_DOC/001_SPEC.md"], "product_designer", "product_designer-2"),
        ("S1-BLK-MAST", ["specs/EPIC_001_DOC/000_000_DOC_MASTER_ORCHESTRATION.md"], "product_designer", "product_designer-2"),
    ):
        _mk(cid, bad_owns, persona=persona_slug)
        with pytest.raises(cns_security.PersonaPermissionError):
            epic_mod.claim_card(ep, cid, agent=agent_name, autonomous=True)

    # 5. Generic autonomous actor without non-code persona remains blocked on docs/** and specs/**/evidence/**
    _mk("S1-GEN-AUTO", ["docs/GUIDE.md"], auto_dispatch=True)
    with pytest.raises(cns_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-GEN-AUTO", agent="worker-b", autonomous=True)

    _mk("S1-GEN-EV", ["specs/EPIC_001_DOC/evidence/EV.md"])
    with pytest.raises(cns_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-GEN-EV", agent="autopilot-worker-1", autonomous=True)

    # 6. Runtime owns_paths expansion outside card YAML remains blocked under autonomous claim
    _mk("S1-EXP", ["docs/BASE.md"], persona="technical_writer")
    with pytest.raises(cns_security.PersonaPermissionError, match="governance envelope"):
        epic_mod.claim_card(ep, "S1-EXP", agent="technical_writer-4", owns_paths=["docs/EXTRA.md"], autonomous=True)


def test_l0_frozen_blocks_even_authorized_non_code_persona_claim(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "claim_L0_repo", tier="L0")
    cns_blueprints.enable_persona_template(repo, "technical_writer")
    cns_config._CONFIG = None
    cns_mandates.clear_governance_cache()
    ep = epic_mod.load_epic(ep_dir)

    epic_mod.new_card(
        ep,
        "S1-L0",
        "Frozen check",
        "S1",
        owns_paths=["docs/GUIDE.md"],
        acceptance="- [x] Pass",
        extra_meta={"persona": "technical_writer"},
    )
    with pytest.raises(cns_security.PersonaPermissionError, match="deny_frozen_tier"):
        epic_mod.claim_card(ep, "S1-L0", agent="technical_writer-1", autonomous=True)


def test_check_pr_allows_l1_l2_non_code_persona_deliverables_and_blocks_locked_paths(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "check_pr_persona_repo", tier="L1")
    cns_blueprints.enable_persona_template(repo, "technical_writer")
    cns_blueprints.enable_persona_template(repo, "product_designer")
    cns_config._CONFIG = None
    cns_mandates.clear_governance_cache()
    ep = epic_mod.load_epic(ep_dir)

    owns = [
        "docs/GUIDE.md",
        "docs/000_INDEX.md",
        "README.md",
        "QUICKSTART.md",
        "specs/EPIC_001_DOC/evidence/EMPIRICAL_TRIAL_REPORT.md",
        "specs/EPIC_001_DOC/reports/SUMMARY.md",
    ]
    epic_mod.new_card(
        ep,
        "S1-01",
        "Publish docs and empirical evidence report",
        "S1",
        owns_paths=owns,
        scope="Update docs and evidence reports",
        acceptance="- [x] Docs and evidence updated",
        extra_meta={
            "persona": "technical_writer",
            "writer_model_family": "claude",
            "auditor_model_family": "gemini",
        },
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "enable personas and add S1-01")
    base_sha = _git(repo, "rev-parse", "HEAD")

    epic_mod.claim_card(ep, "S1-01", agent="technical_writer-1", autonomous=True)

    (repo / "docs").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "GUIDE.md").write_text("# Guide\n", encoding="utf-8")
    (repo / "docs" / "000_INDEX.md").write_text("# Docs Index\n", encoding="utf-8")
    (repo / "README.md").write_text("# Project README\n", encoding="utf-8")
    (repo / "QUICKSTART.md").write_text("# Quickstart\n", encoding="utf-8")
    ev_dir = repo / "specs" / "EPIC_001_DOC" / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "EMPIRICAL_TRIAL_REPORT.md").write_text("# Evidence Report\n", encoding="utf-8")
    rep_dir = repo / "specs" / "EPIC_001_DOC" / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / "SUMMARY.md").write_text("# Summary Report\n", encoding="utf-8")

    ok_script = tmp_path / "ok_verify.py"
    ok_script.write_text("print('verified ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, str(ok_script)], agent="technical_writer-1")
    epic_mod.set_status(ep, "S1-01", "done", "Verified", agent="technical_writer-1", skeptic_by="gemini-verifier")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "complete S1-01")

    for actor_tier in (None, "L1", "L2"):
        res_ok = cns_proof.run_pr_proof_check(
            repo,
            epic_path=ep_dir,
            card_ids=["S1-01"],
            base=base_sha,
            head="HEAD",
            strict=True,
            actor_tier=actor_tier,
        )
        assert res_ok["passed"] is True, (actor_tier, res_ok)
        assert res_ok["exit_code"] == 0, (actor_tier, res_ok)
        assert res_ok["overall_status"] == "pass_verified", (actor_tier, res_ok)
        assert res_ok["blast_radius"]["tier_locked_violations"] == []
        assert res_ok["persona_violations"] == []
        assert res_ok["constitutional_violations"] == []

    # L0_frozen still fails tier lock even for valid non-code persona deliverables
    res_l0 = cns_proof.run_pr_proof_check(
        repo,
        epic_path=ep_dir,
        card_ids=["S1-01"],
        base=base_sha,
        head="HEAD",
        strict=True,
        actor_tier="L0",
    )
    assert res_l0["passed"] is False
    assert res_l0["overall_status"] == "fail_tier_locked"

    # Locked paths remain strictly blocked under L1/L2 check-pr
    epic_mod.new_card(
        ep,
        "S1-02",
        "Attempt epic spec edit under L1",
        "S1",
        owns_paths=["specs/EPIC_001_DOC/001_SPEC.md"],
        acceptance="- [x] Pass",
        extra_meta={
            "persona": "product_designer",
            "writer_model_family": "claude",
            "auditor_model_family": "gemini",
        },
    )
    epic_mod.set_status(ep, "S1-02", "done", "Done", agent="product_designer-1", skeptic_by="gemini-verifier")

    for diff_extras, expected_status in (
        (["specs/EPIC_001_DOC/001_SPEC.md"], "fail_tier_locked"),
        (["specs/EPIC_001_DOC/_cns/DECISIONS.md"], "fail_tier_locked"),
        (["cns/mandates.yaml"], "fail_constitutional_immutable"),
        (["cns/constitution.yaml"], "fail_constitutional_immutable"),
        (["docs/UNOWNED.md"], "fail_tier_locked"),
    ):
        card_id_here = "S1-02" if diff_extras == ["specs/EPIC_001_DOC/001_SPEC.md"] else "S1-01"
        res_bad = cns_proof.run_pr_proof_check(
            repo,
            epic_path=ep_dir,
            card_ids=[card_id_here],
            diff_paths=diff_extras,
            strict=False,
            require_cross_model=False,
            actor_tier="L1",
        )
        assert res_bad["passed"] is False, (diff_extras, res_bad)
        assert res_bad["overall_status"] == expected_status, (diff_extras, res_bad)
