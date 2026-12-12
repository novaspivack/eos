"""Tests for the Design Direction Sprint blueprint, card templates, composable workflow,
optional-precedent capability detection (Mobbin / craft skills), and methodology routing."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_blueprints  # noqa: E402
import eos_config  # noqa: E402
import eos_methodologies  # noqa: E402
import eos_skills  # noqa: E402
import epic as epic_mod  # noqa: E402

TEMPLATES = FRAMEWORK / "eos_templates"
NEW_CARD_TEMPLATES = ("design-precedent-audit", "design-direction-portfolio", "design-pattern-spine")
NEW_TEMPLATE_FILES = tuple(
    [TEMPLATES / "cards" / f"{n}.yaml" for n in NEW_CARD_TEMPLATES]
    + [
        TEMPLATES / "blueprints" / "design-direction-sprint.yaml",
        TEMPLATES / "workflows" / "design-to-delivery.yaml",
    ]
)
FORBIDDEN_EXEC_KEYS = frozenset({"eval", "exec", "shell", "command", "regex", "pattern", "script", "code", "python"})
PRECEDENT_SOURCES = ("auto", "mobbin", "refs_dir", "first_principles")
BLUEPRINT_KEYS = (
    "precedent_ia_audit",
    "direction_portfolio",
    "portfolio_visual_qa",
    "direction_pick",
    "app_wide_pattern_spine",
    "build_handoff",
)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _init_repo(tmp_path: Path, name: str = "dds-repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "owner@example.com")
    _git(repo, "config", "user.name", "Owner")
    (repo / ".gitignore").write_text(".eos-board/\n.eos-local/\n.eos-site/\n", encoding="utf-8")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: dds-test\nworktree:\n  enabled: false\nvalidate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_DDS"
    epic_mod.init_epic(ep_dir, "EPIC_001_DDS", "Design Sprint Test Epic", light=True)
    _git(repo, "add", ".gitignore", "eos", "specs")
    _git(repo, "commit", "-m", "init")
    _ensure_design_studio_team(repo)
    return repo, ep_dir


def _ensure_design_studio_team(repo: Path) -> None:
    """Workflow ``team: design_studio`` must resolve; stub it repo-locally if the built-in is absent."""
    if (eos_blueprints.BUILTIN_TEMPLATES_ROOT / "teams" / "design_studio.yaml").is_file():
        return
    team_dir = repo / "eos" / "templates" / "teams"
    team_dir.mkdir(parents=True, exist_ok=True)
    (team_dir / "design_studio.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "design_studio",
                "title": "Design Studio Team (test stub)",
                "lead": "human",
                "members": ["human"],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_config.clear_module_hook_cache()
    epic_mod.clear_path_caches()
    return fake_home


def _assert_no_forbidden_keys(obj: Any) -> None:
    if isinstance(obj, dict):
        assert not (FORBIDDEN_EXEC_KEYS & {str(k) for k in obj}), obj.keys()
        for v in obj.values():
            _assert_no_forbidden_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_forbidden_keys(item)


def _write_skill(root: Path, slug: str, desc: str = "Local test skill.") -> Path:
    d = root / slug
    d.mkdir(parents=True, exist_ok=True)
    p = d / "SKILL.md"
    p.write_text(f"---\nname: {slug}\ndescription: {desc}\n---\n\n# {slug}\n\n{desc}\n", encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# 1. Card templates & static hygiene
# ---------------------------------------------------------------------------


def test_new_card_templates_load_render_and_encode_core_invariants() -> None:
    by_name = {t["name"]: t for t in eos_blueprints.list_card_templates()}
    for slug in NEW_CARD_TEMPLATES:
        assert slug in by_name
        raw = yaml.safe_load((TEMPLATES / "cards" / f"{slug}.yaml").read_text(encoding="utf-8"))
        _assert_no_forbidden_keys(raw)
        card = eos_blueprints.render_card_from_template(
            slug, variables={"surface": "Orders Console", "product": "Acme", "precedent_source": "mobbin"}
        )
        assert "{{" not in card["title"] + card["scope"] + card["acceptance"]
        assert "Orders Console" in card["title"] or "Acme" in card["title"]
        assert card["status"] == "todo"

    audit = eos_blueprints.render_card_from_template(
        "design-precedent-audit",
        variables={"surface": "Orders", "precedent_source": "auto", "refs_dir": "design/refs"},
    )
    text = audit["scope"] + "\n" + audit["acceptance"]
    for anchor in (
        "Mobbin",
        "search_screens",
        "search_flows",
        "Tip: Install the Mobbin MCP/plugin",
        'refs_dir="design/refs"',
        "Judgement:",
        "First-Principles:",
        "NC-01..NN",
        "modern-web-guidance",
        "`>= 2`",
        "Light, Dark, and RTL",
    ):
        assert anchor in text, anchor
    assert "never name an external product" in text.lower()

    portfolio = eos_blueprints.render_card_from_template("design-direction-portfolio", variables={"surface": "Orders"})
    ptext = portfolio["scope"] + "\n" + portfolio["acceptance"]
    for anchor in (
        "Current (Before)",
        "?theme=",
        "dir=rtl",
        "zero CDN",
        "band-count",
        "1440x900",
        "390x844",
        "Light/Dark",
        "own tokens",
    ):
        assert anchor in ptext, anchor

    spine = eos_blueprints.render_card_from_template("design-pattern-spine", variables={"product": "Acme"})
    stext = spine["scope"] + "\n" + spine["acceptance"]
    for anchor in ("100%", "shared primitives", "token contract", "Do not start until"):
        assert anchor.lower() in stext.lower(), anchor
    assert spine["stage"] == "S2"


def test_new_template_files_are_universal_offline_and_trap_clean() -> None:
    for path in NEW_TEMPLATE_FILES:
        assert path.is_file() and not path.is_symlink(), path
        raw = path.read_text(encoding="utf-8")
        assert "/Users/" not in raw and "Nova" not in raw
        assert not re.search(r"https?://", raw), f"{path.name} must not embed network URLs"
        scan = eos_skills.scan_skill_content(raw)
        assert scan["clean"] is True, f"{path.name}: {scan}"


# ---------------------------------------------------------------------------
# 2. Blueprint load / plan / apply
# ---------------------------------------------------------------------------


def test_blueprint_loads_with_documented_vars_and_cards() -> None:
    bp = eos_blueprints.load_blueprint("design-direction-sprint")
    _assert_no_forbidden_keys(bp)
    assert bp["vars"]["precedent_source"] == "auto"
    assert bp["vars"]["refs_dir"] == ""
    assert bp["vars"]["include_app_wide_spine"] == "true"
    assert bp["vars"]["has_ui"] == "true"
    assert {"product", "surface"} <= set(bp["vars"])
    assert tuple(c["key"] for c in bp["cards"]) == BLUEPRINT_KEYS
    by_key = {c["key"]: c for c in bp["cards"]}
    assert by_key["portfolio_visual_qa"]["template"] == "design-visual-review"
    assert by_key["direction_pick"]["template"] == "human-gate"
    assert by_key["build_handoff"]["template"] == "human-gate"
    assert by_key["app_wide_pattern_spine"]["when"] == "include_app_wide_spine=true"
    for key in ("precedent_ia_audit", "direction_portfolio", "app_wide_pattern_spine"):
        assert by_key[key]["persona"] == "product_designer"
    summary = {b["name"]: b for b in eos_blueprints.list_blueprints()}["design-direction-sprint"]
    assert summary["card_count"] == 6


@pytest.mark.parametrize("precedent_source", PRECEDENT_SOURCES)
@pytest.mark.parametrize("spine", ("true", "false"))
def test_blueprint_apply_dry_run_matrix(tmp_path: Path, precedent_source: str, spine: str) -> None:
    _repo, ep_dir = _init_repo(tmp_path, f"matrix_{precedent_source}_{spine}")
    ep = epic_mod.load_epic(ep_dir)
    res = eos_blueprints.apply_blueprint(
        ep,
        "design-direction-sprint",
        epic_mod=epic_mod,
        variables={
            "product": "Acme",
            "surface": "Orders Console",
            "precedent_source": precedent_source,
            "refs_dir": "design/refs" if precedent_source == "refs_dir" else "",
            "include_app_wide_spine": spine,
        },
        dry_run=True,
    )
    assert res["ok"] is True
    cards = res["cards"]
    expected = 6 if spine == "true" else 5
    assert len(cards) == expected
    titles = [c["title"] for c in cards]
    assert any("Pattern Spine" in t for t in titles) is (spine == "true")
    assert all("{{" not in t for t in titles)

    audit = cards[0]
    assert audit["persona"] == "product_designer"
    assert audit["depends_on"] == []
    gates = [c for c in cards if c.get("template") == "human-gate"]
    assert len(gates) == 2
    pick = next(c for c in cards if "Direction Pick" in c["title"])
    handoff = next(c for c in cards if "Build Handoff" in c["title"])
    # Design-first hard gate: spine and handoff both wait behind the owner's direction pick.
    assert pick["id"] in handoff["depends_on"]
    if spine == "true":
        spine_card = next(c for c in cards if "Pattern Spine" in c["title"])
        assert spine_card["depends_on"] == [pick["id"]]
        assert spine_card["id"] in handoff["depends_on"]


def test_blueprint_precedent_variables_reach_audit_card_and_has_ui_gates_visual_qa(tmp_path: Path) -> None:
    _repo, ep_dir = _init_repo(tmp_path, "vars")
    ep = epic_mod.load_epic(ep_dir)
    res = eos_blueprints.apply_blueprint(
        ep,
        "design-direction-sprint",
        epic_mod=epic_mod,
        variables={
            "product": "Acme",
            "surface": "Orders Console",
            "precedent_source": "refs_dir",
            "refs_dir": "design/refs",
            "has_ui": "false",
        },
        dry_run=False,
    )
    assert len(res["cards"]) == 5
    assert not any("Visual QA" in c["title"] for c in res["cards"])
    audit_scope = (ep_dir / "_eos" / "work" / f"{res['cards'][0]['id']}.md").read_text(encoding="utf-8")
    assert "precedent_source=refs_dir" in audit_scope
    assert 'refs_dir="design/refs"' in audit_scope
    pick = next(c for c in res["cards"] if "Direction Pick" in c["title"])
    portfolio = next(c for c in res["cards"] if "Direction Portfolio" in c["title"])
    assert pick["depends_on"] == [portfolio["id"]]


def test_blueprint_real_apply_writes_valid_cards_and_gates_on_both_spine_modes(tmp_path: Path) -> None:
    for spine, count in (("true", 6), ("false", 5)):
        _repo, ep_dir = _init_repo(tmp_path, f"apply_{spine}")
        ep = epic_mod.load_epic(ep_dir)
        res = eos_blueprints.apply_blueprint(
            ep,
            "design-direction-sprint",
            epic_mod=epic_mod,
            variables={"product": "Acme", "surface": "Orders", "include_app_wide_spine": spine},
            dry_run=False,
        )
        assert res["ok"] is True and len(res["created_ids"]) == count
        cards, errs = epic_mod.load_cards(ep)
        assert errs == []
        rep = epic_mod.validate(ep, strict=True)
        assert rep.errors == [], rep.errors
        gate_cards = [c for c in cards.values() if c.opt("awaiting") == "owner"]
        assert len(gate_cards) == 2
        personas = {c.meta.get("persona") for c in cards.values()}
        assert "product_designer" in personas
        # No sprint card owns production paths: all owned paths live under the design dir.
        for c in cards.values():
            for p in c.lst("owns_paths"):
                assert p.startswith("specs/design_sprint/"), p


# ---------------------------------------------------------------------------
# 3. design-to-delivery composable workflow
# ---------------------------------------------------------------------------


def _ancestors(cards: list[dict[str, Any]], card_id: str) -> set[str]:
    deps = {c["id"]: list(c["depends_on"]) for c in cards}
    seen: set[str] = set()
    stack = list(deps.get(card_id, ()))
    while stack:
        cur = stack.pop()
        if cur not in seen:
            seen.add(cur)
            stack.extend(deps.get(cur, ()))
    return seen


def test_design_to_delivery_workflow_plan_is_bounded_and_streamlined(tmp_path: Path) -> None:
    repo, _ep_dir = _init_repo(tmp_path, "wf")
    wf = eos_blueprints.load_workflow("design-to-delivery", repo_root=repo)
    _assert_no_forbidden_keys(wf)
    assert wf["team"] == "design_studio"
    listed = {w["name"]: w for w in eos_blueprints.list_workflows(include_blueprints=False, repo_root=repo)}
    assert listed["design-to-delivery"]["kind"] == "workflow"
    assert listed["design-to-delivery"]["has_includes"] is True

    plan = eos_blueprints.plan_workflow(
        "design-to-delivery",
        repo_root=repo,
        variables={"product": "Acme", "feature": "Orders UX", "surface": "Orders Console"},
        max_depth=4,
    )
    assert plan["ok"] is True
    assert plan["team"] == "design_studio"
    assert plan["depth_reached"] == 1
    assert plan["max_depth"] == 4
    assert plan["included_workflows"] == ["design-direction-sprint", "rigorous-design-loop"]
    assert plan["card_count"] == len(plan["cards"]) == 11
    assert plan["card_count"] <= eos_blueprints.HARD_MAX_WORKFLOW_CARDS
    assert not any(w.startswith("Unknown workflow variable") for w in plan["warnings"])

    titles = [c["title"] for c in plan["cards"]]
    assert not any("Build Handoff" in t for t in titles)
    assert not any("Design Brief" in t for t in titles)
    assert not any("Owner Design & QA Sign-Off" in t for t in titles)
    gates = [c for c in plan["cards"] if c["awaiting"] == "owner"]
    assert len(gates) == 2  # direction pick + one final delivery gate
    assert "Direction Pick" in gates[0]["title"]
    assert "Delivery Sign-Off" in gates[1]["title"]

    pick = next(c for c in plan["cards"] if "Direction Pick" in c["title"])
    critic = next(c for c in plan["cards"] if "Multi-Critic" in c["title"])
    assert pick["id"] in _ancestors(plan["cards"], critic["id"]), "design review must wait behind the direction pick"
    assert gates[1]["depends_on"]

    lean = eos_blueprints.plan_workflow(
        "design-to-delivery",
        repo_root=repo,
        variables={"feature": "Orders UX", "include_app_wide_spine": "false", "has_ui": "false"},
    )
    # app-wide spine, sprint visual QA, and the design loop's visual review are all dropped.
    assert lean["card_count"] == 11 - 3
    lean_pick = next(c for c in lean["cards"] if "Direction Pick" in c["title"])
    lean_critic = next(c for c in lean["cards"] if "Multi-Critic" in c["title"])
    assert lean_pick["id"] in lean_critic["depends_on"]
    with pytest.raises(eos_blueprints.BlueprintError, match="max_depth=0"):
        eos_blueprints.plan_workflow("design-to-delivery", repo_root=repo, max_depth=0)


# ---------------------------------------------------------------------------
# 4. Capability detection (offline, optional helpers)
# ---------------------------------------------------------------------------


def test_detect_capabilities_mobbin_and_craft_skill_present(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    home = tmp_path / "home"
    _write_skill(repo / ".agents" / "skills", "mobbin-search", "Look up shipped product screens.")
    _write_skill(home / ".gemini" / "config" / "skills", "modern-web-guidance", "Modern web craft guidance.")
    caps = eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=home)
    assert caps["mobbin_available"] is True
    assert caps["mobbin_skills"] == ["mobbin-search"]
    assert caps["craft_skills"] == ["modern-web-guidance"]
    assert caps["recommended_precedent_mode"] == "mobbin"
    assert caps["mobbin_install_tip"] == ""


def test_detect_capabilities_mobbin_found_via_plugin_directory_name(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    home = tmp_path / "home"
    _write_skill(home / ".gemini" / "config" / "plugins" / "mobbin" / "skills", "search-screens", "Screens.")
    caps = eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=home)
    assert caps["mobbin_available"] is True
    assert caps["recommended_precedent_mode"] == "mobbin"


def test_detect_capabilities_only_craft_skill_gives_polite_tip_and_fallback_mode(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _write_skill(repo / ".claude" / "skills", "modern-web-guidance")
    caps = eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=tmp_path / "empty_home")
    assert caps["mobbin_available"] is False
    assert caps["craft_skills"] == ["modern-web-guidance"]
    assert caps["recommended_precedent_mode"] == "refs_dir_or_first_principles"
    tip = caps["mobbin_install_tip"]
    assert tip.startswith("Tip: Install the Mobbin MCP/plugin")
    assert "refs_dir" in tip and "first-principles" in tip and "offline" in tip
    assert tip == eos_methodologies.DESIGN_SPRINT_MOBBIN_TIP


def test_detect_capabilities_neither_present_still_returns_clean_offline_fallback(tmp_path: Path) -> None:
    repo = tmp_path / "bare"
    repo.mkdir()
    caps = eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=tmp_path / "no_home")
    assert caps["mobbin_available"] is False
    assert caps["mobbin_skills"] == [] and caps["craft_skills"] == []
    assert caps["recommended_precedent_mode"] == "refs_dir_or_first_principles"
    assert caps["mobbin_install_tip"]
    # The whole sprint still plans and applies with nothing installed.
    _r, ep_dir = _init_repo(tmp_path, "offline")
    res = eos_blueprints.apply_blueprint(
        epic_mod.load_epic(ep_dir),
        "design-direction-sprint",
        epic_mod=epic_mod,
        variables={"precedent_source": "first_principles"},
        dry_run=True,
    )
    assert res["ok"] is True and len(res["cards"]) == 6


def test_detect_capabilities_extra_roots_and_symlink_safety(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    extra = tmp_path / "extra_skills"
    _write_skill(extra, "ui-design-kit")
    caps = eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=tmp_path / "h", extra_roots=[extra])
    assert caps["craft_skills"] == ["ui-design-kit"]

    # A symlinked skills root must be ignored (never followed).
    outside = tmp_path / "outside"
    _write_skill(outside, "mobbin-evil")
    (repo / ".agents").mkdir()
    (repo / ".agents" / "skills").symlink_to(outside, target_is_directory=True)
    caps2 = eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=tmp_path / "h")
    assert caps2["mobbin_available"] is False


def test_detect_capabilities_can_skip_user_homes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    home = tmp_path / "home"
    _write_skill(home / ".agents" / "skills", "mobbin-search")
    assert eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=home)["mobbin_available"] is True
    skipped = eos_methodologies.detect_design_sprint_capabilities(repo, home_dir=home, include_user_homes=False)
    assert skipped["mobbin_available"] is False and skipped["user_homes_scanned"] is False


def test_methodologies_module_stays_stdlib_offline_and_subprocess_free() -> None:
    tree = ast.parse((FRAMEWORK / "eos_methodologies.py").read_text(encoding="utf-8"))
    banned = {"subprocess", "socket", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "smtplib"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert not ({a.name.split(".")[0] for a in node.names} & banned)
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in banned


# ---------------------------------------------------------------------------
# 5. Methodology routing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "query",
    [
        "visual direction exploration for the dashboard",
        "run a design sprint",
        "IA overhaul of the navigation",
        "redesign exploration with a mockup portfolio",
        "Mobbin precedent for settings screens",
    ],
)
def test_recommend_routes_design_direction_queries(tmp_path: Path, query: str) -> None:
    repo = tmp_path / "bare"
    repo.mkdir()
    recs = eos_methodologies.recommend_methodologies(repo, query, include_user_homes=False)
    ids = [r["id"] for r in recs]
    assert len(recs) <= eos_methodologies.MAX_RECOMMEND_LIMIT
    assert "blueprint:design-direction-sprint" in ids, ids
    assert "composable_workflow:design-to-delivery" in ids, ids
    routed = [
        r for r in recs if r["id"] in ("blueprint:design-direction-sprint", "composable_workflow:design-to-delivery")
    ]
    assert all(r["verdict"] == "allow_direct" for r in routed)
    assert all(r["capability_note"].startswith("mobbin:") for r in routed)
    footer = eos_methodologies.format_methodology_recommendations(recs)
    assert 1 <= len(footer.splitlines()) <= 3
    assert "mobbin:" in footer


def test_recommend_surfaces_mobbin_available_note_and_ignores_unrelated_queries(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _write_skill(repo / ".agents" / "skills", "mobbin-search")
    recs = eos_methodologies.recommend_methodologies(repo, "design sprint visual direction", include_user_homes=False)
    notes = {r["capability_note"] for r in recs if "capability_note" in r}
    assert notes == {"mobbin: available"}

    unrelated = eos_methodologies.recommend_methodologies(repo, "fix flaky database migration test", include_user_homes=False)
    assert all("capability_note" not in r for r in unrelated)
    assert not {r["id"] for r in unrelated} & {
        "blueprint:design-direction-sprint",
        "composable_workflow:design-to-delivery",
    }


def test_product_designer_can_claim_every_design_direction_sprint_card(tmp_path: Path) -> None:
    """Every product_designer card materialized by design-direction-sprint passes read-only claim containment."""
    import eos_config  # noqa: PLC0415
    import eos_security  # noqa: PLC0415
    import epic  # noqa: PLC0415

    repo, ep_dir = _init_repo(tmp_path, "pd_claim_ok")
    ep = epic.load_epic(ep_dir)
    res = eos_blueprints.apply_blueprint(
        ep,
        "design-direction-sprint",
        epic_mod=epic,
        variables={"product": "Acme", "surface": "Dashboard", "include_app_wide_spine": "true"},
        enable_personas=True,
        dry_run=False,
    )
    assert "product_designer" in res["enabled_personas"]
    cfg = eos_config.load_repo_config(repo_root=repo)
    ep_after = epic.load_epic(ep_dir)
    cards_map, errs = epic.load_cards(ep_after)
    assert errs == []
    cards = list(cards_map.values())
    pd_cards = [c for c in cards if c.meta.get("persona") == "product_designer"]
    assert len(pd_cards) == 3
    for card in pd_cards:
        owns = card.lst("owns_paths")
        assert owns, f"{card.id} must have explicit non-empty owns_paths"
        chk = eos_security.check_persona_claim_permission(
            "product_designer",
            owns,
            cfg,
            card_persona="product_designer",
            repo_root=repo,
            enforce_empty_owns=True,
        )
        assert chk["allowed"] is True, f"{card.id} owns={owns} rejected: {chk}"

    # Production code and raw HTML files remain strictly blocked for read-only product_designer.
    blocked_html = eos_security.check_persona_claim_permission(
        "product_designer",
        ["specs/design_sprint/portfolio/index.html"],
        cfg,
        card_persona="product_designer",
        repo_root=repo,
        enforce_empty_owns=True,
    )
    assert blocked_html["allowed"] is False
    blocked_py = eos_security.check_persona_claim_permission(
        "product_designer",
        ["framework/epic.py"],
        cfg,
        card_persona="product_designer",
        repo_root=repo,
        enforce_empty_owns=True,
    )
    assert blocked_py["allowed"] is False


def test_detect_design_sprint_capabilities_blocks_traversal_and_symlink_extra_roots(tmp_path: Path) -> None:
    """Relative '..' traversal and intermediate symlinks in extra_roots cannot escape repo_root."""
    outside = tmp_path / "outside"
    _write_skill(outside / "skills", "mobbin-leak")
    repo = tmp_path / "repo"
    repo.mkdir()
    link_parent = repo / "link_parent"
    try:
        link_parent.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unsupported on this filesystem")

    caps_trav = eos_methodologies.detect_design_sprint_capabilities(
        repo,
        extra_roots=["../outside/skills"],
        include_user_homes=False,
    )
    assert caps_trav["mobbin_available"] is False
    assert caps_trav["mobbin_skills"] == []

    caps_sym = eos_methodologies.detect_design_sprint_capabilities(
        repo,
        extra_roots=["link_parent/skills"],
        include_user_homes=False,
    )
    assert caps_sym["mobbin_available"] is False
    assert caps_sym["mobbin_skills"] == []

    # recommend_methodologies with untrusted repo-configured skill_roots must also block escape.
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "methodologies:\n  skill_roots:\n    - ../outside/skills\n    - link_parent/skills\n",
        encoding="utf-8",
    )
    recs = eos_methodologies.recommend_methodologies(
        repo,
        "run a design sprint visual direction",
        include_user_homes=False,
    )
    notes = {r["capability_note"] for r in recs if "capability_note" in r}
    assert notes and all("not found" in n for n in notes), notes


def test_product_designer_git_claim_write_release_new_subdir_and_blocks_code(tmp_path: Path) -> None:
    """Real git repo: product_designer can claim, write untracked specs/design_sprint/*.md, and release."""
    import subprocess  # noqa: PLC0415
    import eos_security  # noqa: PLC0415
    import epic  # noqa: PLC0415

    repo, ep_dir = _init_repo(tmp_path, "pd_git_release")
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test User"], check=True)
    (repo / ".gitignore").write_text(".eos-board/\n.eos-site/\n.eos-local/\n", encoding="utf-8")

    ep = epic.load_epic(ep_dir)
    eos_blueprints.apply_blueprint(
        ep,
        "design-direction-sprint",
        epic_mod=epic,
        variables={"product": "Acme", "surface": "Dashboard", "include_app_wide_spine": "true"},
        enable_personas=True,
        dry_run=False,
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)

    ep_live = epic.load_epic(ep_dir)
    cards_map, _ = epic.load_cards(ep_live)
    audit_card = next(c for c in cards_map.values() if "Precedent Lookup" in c.title)

    epic.claim_card(ep_live, audit_card.id, agent="product_designer")

    # Write the new untracked markdown deliverable inside a brand-new specs/design_sprint/ subdir
    # PLUS a gitignored offline HTML portfolio preview under .eos-site/design-sprint/index.html.
    audit_file = repo / "specs" / "design_sprint" / "precedent_audit.md"
    audit_file.parent.mkdir(parents=True, exist_ok=True)
    audit_file.write_text("# Precedent Audit\n\nJudgement: baseline audit.\n", encoding="utf-8")
    preview_html = repo / ".eos-site" / "design-sprint" / "index.html"
    preview_html.parent.mkdir(parents=True, exist_ok=True)
    preview_html.write_text("<!doctype html><title>Portfolio</title>", encoding="utf-8")

    # Release succeeds cleanly because git status --porcelain -uall expands the untracked .md file!
    epic.release_card(
        epic.load_epic(ep_dir),
        audit_card.id,
        agent="product_designer",
        status="done",
        note="Precedent audit written.",
    )

    # Now verify an untracked .html file inside tracked specs/design_sprint/ IS caught and blocked on release.
    portfolio_card = next(c for c in cards_map.values() if "Offline Direction Portfolio" in c.title)
    epic.claim_card(epic.load_epic(ep_dir), portfolio_card.id, agent="product_designer")
    bad_html = repo / "specs" / "design_sprint" / "leak.html"
    bad_html.write_text("<script>alert(1)</script>", encoding="utf-8")
    with pytest.raises(eos_security.PersonaPermissionError):
        epic.release_card(
            epic.load_epic(ep_dir),
            portfolio_card.id,
            agent="product_designer",
            status="done",
            note="Should fail on raw HTML",
        )
