"""Tests for EOS v1.9.0 Default AI Constitution (Layer 0.5), 9 Mandate Templates & Blueprint Loader (S1-06)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_blueprints  # noqa: E402

EXPECTED_GUIDED_IDS: tuple[str, ...] = (
    "solo-builder",
    "oss-maintainer-community",
    "full-team-engineering",
)

EXPECTED_DEPARTMENT_IDS: tuple[str, ...] = (
    "community-support",
    "docs-knowledge-factory",
    "executive-private-backoffice",
    "research-formal-methods",
    "security-appsec",
    "sre-operations",
)

EXPECTED_ALL_9_IDS: tuple[str, ...] = EXPECTED_GUIDED_IDS + EXPECTED_DEPARTMENT_IDS

ALLOWED_OPERATORS: frozenset[str] = frozenset({
    "eq",
    "neq",
    "in",
    "not_in",
    "contains_ci",
    "startswith_ci",
    "endswith_ci",
    "lt",
    "lte",
    "gt",
    "gte",
    "exists",
    "glob_exact",
    "has_tag",
})

ALLOWED_VERDICTS: frozenset[str] = frozenset({
    "allow",
    "draft_only",
    "require_cosign",
    "hold_for_human",
    "deny",
})

FORBIDDEN_EXECUTABLE_KEYS: frozenset[str] = frozenset({
    "eval",
    "exec",
    "shell",
    "command",
    "regex",
    "pattern",
    "script",
    "code",
    "python",
})


def _walk_predicate(node: Any, *, depth: int = 1) -> int:
    """Validate declarative predicate AST structure, depth, and closed operators; return clause count."""
    assert depth <= 4, f"Predicate depth {depth} exceeds max_depth 4"
    assert isinstance(node, dict), f"Predicate node must be mapping, got {type(node).__name__}"
    bad_keys = FORBIDDEN_EXECUTABLE_KEYS & set(node.keys())
    assert not bad_keys, f"Forbidden executable/regex keys in predicate: {sorted(bad_keys)}"

    if "all" in node or "any" in node:
        branch_key = "all" if "all" in node else "any"
        children = node[branch_key]
        assert isinstance(children, list) and children, f"{branch_key} must be a non-empty list"
        return sum(_walk_predicate(child, depth=depth + 1) for child in children)

    if "not" in node:
        return _walk_predicate(node["not"], depth=depth + 1)

    assert "field" in node and isinstance(node["field"], str) and node["field"].strip()
    assert "op" in node and node["op"] in ALLOWED_OPERATORS, f"Disallowed operator: {node.get('op')!r}"
    assert "value" in node, "Leaf predicate must specify 'value'"
    return 1


def _assert_no_forbidden_keys_recursive(obj: Any) -> None:
    if isinstance(obj, dict):
        bad = FORBIDDEN_EXECUTABLE_KEYS & set(obj.keys())
        assert not bad, f"Forbidden keys found: {sorted(bad)}"
        for v in obj.values():
            _assert_no_forbidden_keys_recursive(v)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_forbidden_keys_recursive(item)


def test_mandate_and_constitution_dirs_exist_without_symlinks() -> None:
    mdir = cns_blueprints.mandate_templates_dir()
    cdir = cns_blueprints.constitution_templates_dir()
    assert mdir.is_dir() and not mdir.is_symlink()
    assert cdir.is_dir() and not cdir.is_symlink()
    yaml_files = sorted(p.stem for p in mdir.glob("*.yaml"))
    assert len(yaml_files) == 9
    assert set(yaml_files) == set(EXPECTED_ALL_9_IDS)


def test_list_mandate_templates_ordering_and_metadata() -> None:
    listed = cns_blueprints.list_mandate_templates()
    ids = [item["id"] for item in listed]
    assert len(ids) == 9
    assert len(set(ids)) == 9
    assert tuple(ids[:3]) == EXPECTED_GUIDED_IDS
    assert tuple(ids[3:]) == EXPECTED_DEPARTMENT_IDS

    for idx, item in enumerate(listed[:3], start=1):
        assert item["preset_group"] == "guided_primary"
        assert item["guided_order"] == idx

    for item in listed[3:]:
        assert item["preset_group"] == "department"
        assert item["guided_order"] is None


@pytest.mark.parametrize("template_id", EXPECTED_ALL_9_IDS)
def test_all_9_mandate_templates_yaml_and_declarative_schema(template_id: str) -> None:
    raw_path = cns_blueprints.mandate_templates_dir() / f"{template_id}.yaml"
    assert raw_path.is_file() and not raw_path.is_symlink()
    parsed = yaml.safe_load(raw_path.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)
    _assert_no_forbidden_keys_recursive(parsed)

    assert parsed["schema_version"] == 1
    assert parsed["id"] == template_id
    assert isinstance(parsed["name"], str) and parsed["name"].strip()
    assert isinstance(parsed["description"], str) and parsed["description"].strip()
    assert parsed["preset_group"] in ("guided_primary", "department")
    assert parsed["enforcement_mode"] in ("shadow", "enforced")
    assert parsed["self_improvement_tier"] in ("L1", "L2", "L3")
    assert isinstance(parsed["private_departments"], list)

    dials = parsed["dials"]
    assert isinstance(dials, dict)
    for dial_name in cns_blueprints.MANDATE_REQUIRED_DIALS:
        assert dial_name in dials, f"Missing dial {dial_name} in {template_id}"
    assert len(dials) == 8
    assert isinstance(dials["daily_cap_usd"], (int, float)) and dials["daily_cap_usd"] > 0
    assert isinstance(dials["spend_cap_hourly_usd"], (int, float)) and dials["spend_cap_hourly_usd"] > 0
    assert dials["spend_cap_hourly_usd"] <= dials["daily_cap_usd"]
    assert isinstance(dials["max_workers"], int) and not isinstance(dials["max_workers"], bool) and dials["max_workers"] >= 1
    assert isinstance(dials["max_waves"], int) and not isinstance(dials["max_waves"], bool) and dials["max_waves"] >= 1
    assert isinstance(dials["max_self_heal_retries"], int) and not isinstance(dials["max_self_heal_retries"], bool)
    assert isinstance(dials["max_runner_invocations_per_hour"], int) and dials["max_runner_invocations_per_hour"] >= 1
    assert isinstance(dials["max_reflex_wakes_per_minute"], int) and dials["max_reflex_wakes_per_minute"] >= 1
    assert dials["auto_pr"] in ("off", "draft")

    dispute = parsed["dispute_escalation"]
    assert isinstance(dispute, dict)
    assert dispute["max_stage"] == 4
    assert dispute["stage_4_human_required_for_blocking_decisions"] is True
    assert dispute["arbiter_cascade_limit"] == 1
    assert dispute["on_expire"] == "hold_until_human_resume"

    rules = parsed["rules"]
    assert isinstance(rules, list) and 1 <= len(rules) <= 200
    seen_rule_ids: set[str] = set()
    for rule in rules:
        assert isinstance(rule, dict)
        rid = rule["id"]
        assert isinstance(rid, str) and rid and rid not in seen_rule_ids
        seen_rule_ids.add(rid)
        assert isinstance(rule["description"], str) and rule["description"].strip()
        assert rule["verdict"] in ALLOWED_VERDICTS
        clauses = _walk_predicate(rule["when"])
        assert 1 <= clauses <= 16

    loaded = cns_blueprints.load_mandate_template(template_id)
    assert loaded["id"] == template_id
    assert loaded["_source"] == "builtin"
    assert loaded["dials"] == dials


def test_executive_private_backoffice_visibility_and_isolation() -> None:
    exec_tpl = cns_blueprints.load_mandate_template("executive-private-backoffice")
    assert exec_tpl["visibility"] == "private"
    assert exec_tpl["private_department"] is True
    assert "executive-private-backoffice" in exec_tpl["private_departments"]
    assert exec_tpl["dials"]["auto_pr"] == "off"
    assert exec_tpl["dispute_escalation"]["stage_2_arbiter"] is False

    for other_id in EXPECTED_ALL_9_IDS:
        if other_id == "executive-private-backoffice":
            continue
        other = cns_blueprints.load_mandate_template(other_id)
        assert other["visibility"] == "public"
        assert other["private_department"] is False


def test_default_eos_ai_constitution_loader_and_articles() -> None:
    loaded = cns_blueprints.load_default_constitution()
    assert set(loaded.keys()) == {"yaml", "markdown", "yaml_path", "markdown_path", "sha256"}
    assert len(loaded["sha256"]) == 64
    assert Path(loaded["yaml_path"]).is_file()
    assert Path(loaded["markdown_path"]).is_file()

    cyaml = loaded["yaml"]
    assert cyaml["schema_version"] == 1
    assert cyaml["layer"] == "0.5"
    assert cyaml["immutable_to_agents"] is True
    assert cyaml["fair_competition_clause"] is True

    articles = cyaml["articles"]
    assert isinstance(articles, list) and len(articles) == 5
    expected_ids = ["article_1", "article_2", "article_3", "article_4", "article_5"]
    expected_romans = ["I", "II", "III", "IV", "V"]
    assert [a["id"] for a in articles] == expected_ids
    assert [a["roman"] for a in articles] == expected_romans

    for art in articles:
        assert isinstance(art["title"], str) and art["title"].strip()
        assert isinstance(art["summary"], str) and art["summary"].strip()
        assert isinstance(art["prime_directives"], list) and art["prime_directives"]
        assert isinstance(art["enforcement_checks"], list) and art["enforcement_checks"]
        assert isinstance(art["non_goals_and_fair_competition"], list) and art["non_goals_and_fair_competition"]
        assert isinstance(art["references"], list) and art["references"]

    art1_text = " ".join(articles[0]["non_goals_and_fair_competition"]) + " " + articles[0]["summary"]
    assert "fair competition" in art1_text.lower()
    assert "defensive security" in art1_text.lower()

    md = loaded["markdown"]
    for roman in expected_romans:
        assert f"## Article {roman}" in md
    assert "Fair-Competition Clause" in md
    assert "PD1" in md and "PD5" in md
    assert "Logical Foundations for Ethical AI" in md
    assert "Constitutional AI" in md


def test_wheel_packaged_layout_and_repo_local_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_pkg_fw = tmp_path / "site-packages" / "swarmcns_pkg" / "_framework"
    shutil.copytree(FRAMEWORK / "cns_templates", fake_pkg_fw / "cns_templates")

    monkeypatch.setattr(cns_blueprints, "BUILTIN_TEMPLATES_ROOT", fake_pkg_fw / "cns_templates")
    assert cns_blueprints.mandate_templates_dir() == (fake_pkg_fw / "cns_templates" / "mandates").resolve()
    assert cns_blueprints.constitution_templates_dir() == (fake_pkg_fw / "cns_templates" / "constitution").resolve()

    pkg_list = cns_blueprints.list_mandate_templates()
    assert [x["id"] for x in pkg_list] == list(EXPECTED_ALL_9_IDS)
    pkg_const = cns_blueprints.load_default_constitution()
    assert pkg_const["yaml"]["immutable_to_agents"] is True

    # Repo-local override adds a custom mandate template cleanly
    repo = tmp_path / "repo"
    local_mandates = repo / "eos" / "templates" / "mandates"
    local_mandates.mkdir(parents=True)
    (local_mandates / "custom-dept.yaml").write_text(
        yaml.safe_dump({
            "schema_version": 1,
            "id": "custom-dept",
            "name": "Custom Department",
            "description": "Repo-local department template.",
            "preset_group": "department",
            "visibility": "public",
            "private_department": False,
            "enforcement_mode": "enforced",
            "self_improvement_tier": "L1",
            "dials": {
                "daily_cap_usd": 12.0,
                "spend_cap_hourly_usd": 3.0,
                "max_workers": 1,
                "max_waves": 1,
                "max_self_heal_retries": 1,
                "max_runner_invocations_per_hour": 5,
                "max_reflex_wakes_per_minute": 2,
                "auto_pr": "off",
            },
            "dispute_escalation": {
                "max_stage": 4,
                "stage_1_auto": True,
                "stage_2_arbiter": True,
                "stage_3_cosign": True,
                "stage_4_human_required_for_blocking_decisions": True,
                "arbiter_cascade_limit": 1,
                "on_expire": "hold_until_human_resume",
            },
            "private_departments": [],
            "rules": [
                {
                    "id": "custom-hold-pr",
                    "description": "Hold auto PR",
                    "verdict": "hold_for_human",
                    "when": {"field": "action", "op": "eq", "value": "auto_pr"},
                }
            ],
        }),
        encoding="utf-8",
    )
    with_repo = cns_blueprints.list_mandate_templates(repo_root=repo)
    assert any(item["id"] == "custom-dept" and item["source"] == "repo" for item in with_repo)
    custom = cns_blueprints.load_mandate_template("custom-dept", repo_root=repo)
    assert custom["name"] == "Custom Department"


def test_unknown_template_and_symlink_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(cns_blueprints.BlueprintError, match="Unknown mandate template"):
        cns_blueprints.load_mandate_template("does-not-exist")

    with pytest.raises(cns_blueprints.BlueprintError, match="Invalid mandate template name"):
        cns_blueprints.load_mandate_template("../escape")

    # Symlinked constitution file fails closed
    bad_root = tmp_path / "bad_templates"
    bad_const = bad_root / "constitution"
    bad_const.mkdir(parents=True)
    target_yaml = tmp_path / "outside.yaml"
    target_yaml.write_text("schema_version: 1\nlayer: '0.5'\nimmutable_to_agents: true\n", encoding="utf-8")
    (bad_const / "cns_ai_constitution.yaml").symlink_to(target_yaml)
    (bad_const / "CNS_AI_CONSTITUTION.md").write_text("# Fake", encoding="utf-8")
    monkeypatch.setattr(cns_blueprints, "BUILTIN_TEMPLATES_ROOT", bad_root)
    with pytest.raises(cns_blueprints.BlueprintError, match="symlink"):
        cns_blueprints.load_default_constitution()


def test_existing_card_templates_and_blueprints_intact() -> None:
    assert len(cns_blueprints.list_card_templates()) >= 20
    assert len(cns_blueprints.list_blueprints()) >= 13
