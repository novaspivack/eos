"""Tests for EOS v1.8.0 Methodology Packs: 20 Card Templates, 13 Loop Blueprints, /eos-design & Recipes (S1-06)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic
import eos_blueprints
import eos_config

EXPECTED_NEW_TEMPLATES: tuple[tuple[str, str, str], ...] = (
    ("S1-01", "perf-hotpath-audit", "S1"),
    ("S2-01", "perf-rust-jit-eval", "S2"),
    ("S2-02", "security-audit-sweep", "S2"),
    ("REL-01", "release-formal-qa", "REL"),
    ("S1-02", "design-brief", "S1"),
    ("S1-03", "design-multi-critic", "S1"),
    ("S2-03", "design-visual-review", "S2"),
    ("S2-04", "eval-regression-gate", "S2"),
    ("S2-05", "migration-safety", "S2"),
    ("S2-06", "sre-ops-round", "S2"),
)

EXPECTED_ALL_20_TEMPLATES: frozenset[str] = frozenset({
    "autoresearch-run",
    "cold-eye-align",
    "cross-seam-hunt",
    "crucible",
    "formal-verify",
    "human-gate",
    "lean-audit",
    "lean-sorry-fill",
    "ui-showcase-deck",
    "visual-qa",
    "perf-hotpath-audit",
    "perf-rust-jit-eval",
    "security-audit-sweep",
    "release-formal-qa",
    "design-brief",
    "design-multi-critic",
    "design-visual-review",
    "eval-regression-gate",
    "migration-safety",
    "sre-ops-round",
})

EXPECTED_NEW_BLUEPRINTS: frozenset[str] = frozenset({
    "profile-guided-speedup",
    "verified-release",
    "rigorous-design-loop",
    "system-redesign-audit",
    "eval-driven-feature",
    "expand-contract-migration",
    "incident-postmortem-loop",
    "hygiene-and-docs-sweep",
})

EXPECTED_ALL_13_BLUEPRINTS: frozenset[str] = frozenset({
    "autoresearch",
    "hardened-epic",
    "lean-proof-campaign",
    "nested-program",
    "research-discovery",
    *EXPECTED_NEW_BLUEPRINTS,
})


def _init_repo(tmp_path: Path, name: str, *, modules: list[str] | None = None) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "dev@example.com"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Dev"], check=True, capture_output=True)
    eos_dir = repo / "eos"
    eos_dir.mkdir()
    cfg = (
        "repo_id: bp-v18-test\n"
        "tool_path: eos/epic.py\n"
        "brief:\n  footer_template: portable\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
    )
    if modules:
        cfg += "modules: [" + ", ".join(modules) + "]\n"
        for m in modules:
            mdir = eos_dir / "modules" / m
            src_mdir = ROOT / "modules" / m
            if src_mdir.is_dir():
                shutil.copytree(
                    src_mdir,
                    mdir,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                )
            else:
                mdir.mkdir(parents=True, exist_ok=True)
                (mdir / "hooks.py").write_text("CARD_KEYS = ()\n", encoding="utf-8")
    (eos_dir / "eos_repo_config.yaml").write_text(cfg, encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_V18"
    epic.init_epic(ep_dir, "EPIC_001_V18", "v1.8.0 Blueprint Test Epic", light=True)
    return repo, ep_dir


def test_all_20_card_templates_and_13_blueprints_discovered() -> None:
    tpls = eos_blueprints.list_card_templates()
    tpl_names = {t["name"] for t in tpls}
    assert len(tpl_names) >= 20
    assert EXPECTED_ALL_20_TEMPLATES.issubset(tpl_names)

    bps = eos_blueprints.list_blueprints()
    bp_names = {b["name"] for b in bps}
    assert len(bp_names) >= 13
    assert EXPECTED_ALL_13_BLUEPRINTS.issubset(bp_names)

    rel_tpl = eos_blueprints.load_card_template("release-formal-qa")
    assert rel_tpl["stage"] == "REL"
    assert rel_tpl["required_modules"] == ["releases"]

    rel_bp = eos_blueprints.load_blueprint("verified-release")
    assert rel_bp["required_modules"] == ["releases"]


def test_all_10_new_card_templates_instantiate_and_validate_strictly(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    _, ep_dir = _init_repo(tmp_path, "v18_cards_repo", modules=["releases"])
    ep = epic.load_epic(ep_dir)

    for cid, tpl, expected_stage in EXPECTED_NEW_TEMPLATES:
        rc = epic.main(["new", cid, "--epic", str(ep_dir), "--template", tpl])
        assert rc == 0, f"Failed creating card {cid} from template {tpl}"
        cards, errs = epic.load_cards(ep)
        assert errs == []
        assert cards[cid].stage == expected_stage

    cards, errs = epic.load_cards(ep)
    assert errs == []
    assert len(cards) == 10
    assert cards["REL-01"].meta.get("release_tag") == "v1.0.0"
    assert cards["REL-01"].meta.get("rollback_plan")
    assert "ast_purity == pure_cpu" in cards["S2-01"].body
    assert "self_cpu >= 10%" in cards["S2-01"].body

    epic.render_epic(ep)
    rep = epic.validate(ep, strict=True)
    assert rep.errors == [], f"Unexpected validation errors: {rep.errors}"


def test_release_formal_qa_and_verified_release_require_releases_module(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    _, ep_plain_dir = _init_repo(tmp_path, "v18_no_releases")
    ep_plain = epic.load_epic(ep_plain_dir)

    with pytest.raises(eos_blueprints.BlueprintError, match="releases"):
        eos_blueprints.render_card_from_template("release-formal-qa", repo_root=ep_plain.repo_root)

    with pytest.raises(eos_blueprints.BlueprintError, match="releases"):
        eos_blueprints.apply_blueprint(ep_plain, "verified-release", epic_mod=epic, dry_run=True)

    eos_config.clear_module_hook_cache()
    _, ep_rel_dir = _init_repo(tmp_path, "v18_with_releases", modules=["releases"])
    ep_rel = epic.load_epic(ep_rel_dir)

    dry_no_ui = eos_blueprints.apply_blueprint(
        ep_rel,
        "verified-release",
        epic_mod=epic,
        variables={"release_tag": "v2.1.0", "previous_tag": "v2.0.0", "has_ui": "false"},
        dry_run=True,
    )
    assert dry_no_ui["ok"] is True
    assert len(dry_no_ui["cards"]) == 5

    res = eos_blueprints.apply_blueprint(
        ep_rel,
        "verified-release",
        epic_mod=epic,
        variables={"release_tag": "v2.1.0", "previous_tag": "v2.0.0", "has_ui": "true"},
        dry_run=False,
    )
    assert res["ok"] is True
    assert len(res["created_ids"]) == 6
    assert any(cid.startswith("REL-") for cid in res["created_ids"])

    epic.render_epic(ep_rel)
    rep = epic.validate(ep_rel, strict=True)
    assert rep.errors == [], f"Unexpected validation errors for verified-release: {rep.errors}"


@pytest.mark.parametrize(
    "bp_name,variables,expected_count",
    [
        ("profile-guided-speedup", {"include_native_eval": "false"}, 5),
        ("profile-guided-speedup", {"include_native_eval": "true"}, 6),
        ("rigorous-design-loop", {"has_ui": "false"}, 5),
        ("rigorous-design-loop", {"has_ui": "true"}, 6),
        ("system-redesign-audit", {"has_ui": "false"}, 5),
        ("system-redesign-audit", {"has_ui": "true"}, 6),
        ("eval-driven-feature", {}, 5),
        ("expand-contract-migration", {}, 5),
        ("incident-postmortem-loop", {}, 5),
        ("hygiene-and-docs-sweep", {}, 5),
    ],
)
def test_new_loop_blueprints_apply_atomically_and_validate_strictly(
    tmp_path: Path,
    bp_name: str,
    variables: dict[str, str],
    expected_count: int,
) -> None:
    eos_config.clear_module_hook_cache()
    slug = f"{bp_name}_{'_'.join(f'{k}_{v}' for k, v in sorted(variables.items())) or 'default'}"
    _, ep_dir = _init_repo(tmp_path, slug)
    ep = epic.load_epic(ep_dir)

    dry = eos_blueprints.apply_blueprint(ep, bp_name, epic_mod=epic, variables=variables, dry_run=True)
    assert dry["ok"] is True
    assert len(dry["cards"]) == expected_count
    assert not list(ep.work.glob("*.md"))

    res = eos_blueprints.apply_blueprint(ep, bp_name, epic_mod=epic, variables=variables, dry_run=False)
    assert res["ok"] is True
    assert len(res["created_ids"]) == expected_count

    epic.render_epic(ep)
    rep = epic.validate(ep, strict=True)
    assert rep.errors == [], f"{bp_name} validation errors: {rep.errors}"


def test_eos_design_13th_slash_command_content_and_parity() -> None:
    ag_design = ROOT / "plugins" / "antigravity-eos" / "skills" / "eos-design" / "SKILL.md"
    ap_design = ROOT / "plugins" / "agent-plugin" / "skills" / "eos-design" / "SKILL.md"
    cl_design = ROOT / "plugins" / "claude-eos" / "commands" / "eos-design.md"
    ag_eos = ROOT / "plugins" / "antigravity-eos" / "skills" / "eos" / "SKILL.md"
    ap_eos = ROOT / "plugins" / "agent-plugin" / "skills" / "eos" / "SKILL.md"

    ag_text = ag_design.read_text(encoding="utf-8")
    ap_text = ap_design.read_text(encoding="utf-8")
    cl_text = cl_design.read_text(encoding="utf-8")

    assert ag_text == ap_text
    assert ag_eos.read_text(encoding="utf-8") == ap_eos.read_text(encoding="utf-8")
    assert "/eos-design" in ag_eos.read_text(encoding="utf-8")
    assert "$ARGUMENTS" in cl_text

    for text in (ag_text, cl_text):
        for token in (
            "Step 0a",
            "30 LOC",
            "Step 0b",
            "visual_ui",
            "product_workflow",
            "system_api_data",
            "redesign_audit",
            "Step 0c",
            "modern-web-guidance",
            "Step 1",
            "Step 2",
            "Step 3",
        ):
            assert token in text, f"Missing {token!r} in /eos-design prompt"


def test_opt_in_ci_and_integration_recipes_present_and_safe() -> None:
    eval_ci = ROOT / "examples" / "ci" / "eos-eval-regression-gate.yml"
    hygiene_ci = ROOT / "examples" / "ci" / "eos-hygiene-docs-sweep.yml"
    sre_md = ROOT / "examples" / "integrations" / "sre-ops-round-automation.md"
    inbox_md = ROOT / "examples" / "integrations" / "inbox-email-pull-automation.md"
    gemini_md = ROOT / "examples" / "integrations" / "google-workspace-gemini-eos.md"

    for p in (eval_ci, hygiene_ci, sre_md, inbox_md, gemini_md):
        assert p.is_file(), f"Missing recipe {p}"

    import yaml

    for ci_path in (eval_ci, hygiene_ci):
        raw = ci_path.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw)
        triggers = doc.get(True, doc.get("on", {}))
        assert "pull_request_target" not in triggers
        assert "${{ github.event." not in raw
        assert "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683" in raw
        assert "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065" in raw

    sre_text = sre_md.read_text(encoding="utf-8")
    assert "sre-ops-round" in sre_text
    assert "IsDaemon: true" in sre_text

    inbox_text = inbox_md.read_text(encoding="utf-8")
    assert "<mailbox>+eos-inbox[-<repo>]@<domain>" in inbox_text or "<mailbox>+eos-inbox@<domain>" in inbox_text
    assert "sync-email" in inbox_text
    assert "--watch-inbox" in inbox_text

    gemini_text = gemini_md.read_text(encoding="utf-8")
    for token in (
        "workspace.google.com/gemini",
        "<mailbox>+eos-inbox@<domain>",
        "<mailbox>+eos-inbox-<repo>@<domain>",
        "epic.py snapshot",
        "repository_dispatch",
        "--client gemini-cli",
        "~/.gemini/settings.json",
        "GEMINI.md",
    ):
        assert token in gemini_text, f"Missing {token!r} in google-workspace-gemini-eos.md"
