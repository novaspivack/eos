"""Tests for /eos-panel IDE plugin skill/command and Autopilot Cognitive Methodologies."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))

import eos_autopilot_kernel  # noqa: E402
import eos_config  # noqa: E402
import eos_methodologies  # noqa: E402
import eos_skills  # noqa: E402
import epic as epic_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.setenv("EOS_MASTER_POLICY_PATH", str(fake_home / ".eos" / "master_policy.yaml"))
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    epic_mod.clear_path_caches()
    epic_mod.clear_repo_config_cache()
    return fake_home


def _init_min_repo(tmp_path: Path, name: str = "panel_ap_repo", *, extra_cfg: dict[str, Any] | None = None) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "tester@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n.eos-site/\n", encoding="utf-8")
    (repo / "eos").mkdir(parents=True, exist_ok=True)
    rc: dict[str, Any] = {
        "schema_version": 1,
        "repo_id": f"{name}-id",
        "modules": ["autopilot"],
        "autopilot": {"enabled": True},
    }
    if extra_cfg:
        rc.update(extra_cfg)
    (repo / "eos" / "eos_repo_config.yaml").write_text(yaml.safe_dump(rc, sort_keys=False), encoding="utf-8")
    return repo


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str, int]:
    assert text.startswith("---\n")
    end_idx = text.find("\n---\n", 4)
    assert end_idx != -1
    fm = yaml.safe_load(text[4:end_idx])
    assert isinstance(fm, dict)
    return fm, text[end_idx + 5 :], end_idx + 5


# ---------------------------------------------------------------------------
# 1. /eos-panel Skill & Command across all 3 IDE plugin bundles
# ---------------------------------------------------------------------------


def test_eos_panel_bundle_files_scan_budget_and_discovery() -> None:
    ag_path = REPO_ROOT / "plugins" / "antigravity-eos" / "skills" / "eos-panel" / "SKILL.md"
    ap_path = REPO_ROOT / "plugins" / "agent-plugin" / "skills" / "eos-panel" / "SKILL.md"
    cl_path = REPO_ROOT / "plugins" / "claude-eos" / "commands" / "eos-panel.md"

    for p in (ag_path, ap_path, cl_path):
        assert p.is_file(), f"Missing {p}"

    ag_txt = ag_path.read_text(encoding="utf-8")
    ap_txt = ap_path.read_text(encoding="utf-8")
    cl_txt = cl_path.read_text(encoding="utf-8")
    assert ag_txt == ap_txt

    for path_obj, txt in ((ag_path, ag_txt), (ap_path, ap_txt), (cl_path, cl_txt)):
        fm, body, fm_len = _parse_frontmatter(txt)
        assert fm["license"] == "AGPL-3.0", f"{path_obj} must declare AGPL-3.0"
        assert fm_len <= 450, f"{path_obj} frontmatter exceeds 450 chars"
        scan = eos_skills.scan_skill_content(txt, repo_root=REPO_ROOT)
        assert scan["clean"] is True, f"{path_obj} failed scan_skill_content: {scan['findings']}"
        for required_tok in (
            "Moderator",
            "open_dialectic",
            "roundtable",
            "formal_debate",
            "standardized_questionnaire",
            "standardized_questions",
            "advisory_review",
            "management_team",
            "board_of_directors",
            "Genius Team",
            "Tiger Team",
            "Board of Directors",
            "Management Team",
            "Expert Panel",
            "blueprint apply dialectical-panel",
            "--template dialectical-panel",
        ):
            assert required_tok in body, f"{path_obj} missing {required_tok!r}"
        assert "$ARGUMENTS" in body if path_obj == cl_path else True

    # Total Antigravity plugin frontmatter budget stays well under 5,000 chars
    fm_re = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
    skills_dir = REPO_ROOT / "plugins" / "antigravity-eos" / "skills"
    skill_files = sorted(skills_dir.glob("*/SKILL.md"))
    assert len(skill_files) == 16
    total_fm = sum(len(fm_re.match(sf.read_text(encoding="utf-8")).group(0)) for sf in skill_files)
    assert total_fm < 5000

    # Discovered by eos_methodologies.index_available_methodologies() as workflow:eos-panel
    indexed = eos_methodologies.index_available_methodologies(REPO_ROOT, include_user_homes=False)
    by_id = {item["id"]: item for item in indexed}
    assert "workflow:eos-panel" in by_id
    assert by_id["workflow:eos-panel"]["name"] == "/eos-panel"
    assert by_id["workflow:eos-panel"]["kind"] == "workflow"


# ---------------------------------------------------------------------------
# 2. autopilot.cognitive_methodologies Parsing, Validation & Monotonic Clamp
# ---------------------------------------------------------------------------


def test_cognitive_methodologies_defaults_validation_and_monotonic_clamping() -> None:
    assert eos_config.DEFAULT_AUTOPILOT_COGNITIVE_METHODOLOGIES["mode"] == "recommend_only"
    assert eos_config.DEFAULT_AUTOPILOT_COGNITIVE_METHODOLOGIES["require_budget_zone"] == "green"
    assert eos_config.DEFAULT_AUTOPILOT_COGNITIVE_METHODOLOGIES["min_rewinds_before_breakthrough"] == 2
    assert eos_config.DEFAULT_AUTOPILOT_COGNITIVE_METHODOLOGIES["max_panels_per_epic"] == 2
    assert eos_config.DEFAULT_AUTOPILOT_COGNITIVE_METHODOLOGIES["max_breakthroughs_per_epic"] == 2
    assert eos_config.DEFAULT_AUTOPILOT_COGNITIVE_METHODOLOGIES["allowed_methodologies"] == [
        "breakthrough-discovery",
        "dialectical-panel",
        "rigorous-design-loop",
    ]

    # Defaults loaded cleanly
    ap_def = eos_config.load_autopilot_config({}, master_policy={})
    cm_def = ap_def["cognitive_methodologies"]
    assert cm_def["mode"] == "recommend_only"
    assert cm_def["require_budget_zone"] == "green"
    assert cm_def["min_rewinds_before_breakthrough"] == 2
    assert cm_def["max_panels_per_epic"] == 2
    assert cm_def["max_breakthroughs_per_epic"] == 2
    assert cm_def["allowed_methodologies"] == [
        "breakthrough-discovery",
        "dialectical-panel",
        "rigorous-design-loop",
    ]

    # Validation catches bad values
    assert eos_config.validate_autopilot_config({"autopilot": {"cognitive_methodologies": "bad"}})
    bad_errs = eos_config.validate_autopilot_config(
        {
            "autopilot": {
                "cognitive_methodologies": {
                    "mode": "yolo",
                    "require_budget_zone": "purple",
                    "min_rewinds_before_breakthrough": 0,
                    "max_panels_per_epic": 99,
                    "max_breakthroughs_per_epic": True,
                    "allowed_methodologies": ["breakthrough-discovery", ""],
                }
            }
        }
    )
    assert len(bad_errs) == 6
    assert eos_config.validate_autopilot_config(
        {
            "autopilot": {
                "cognitive_methodologies": {
                    "mode": "auto_spawn",
                    "require_budget_zone": "green",
                    "min_rewinds_before_breakthrough": 3,
                    "max_panels_per_epic": 1,
                    "max_breakthroughs_per_epic": 2,
                    "allowed_methodologies": ["breakthrough-discovery", "dialectical-panel"],
                }
            }
        }
    ) == []

    # Monotonic tightening: master_policy can tighten auto_spawn -> recommend_only -> off,
    # lower caps, raise min_rewinds_before_breakthrough, and intersect allowed_methodologies.
    repo_cfg = {
        "autopilot": {
            "enabled": True,
            "cognitive_methodologies": {
                "mode": "auto_spawn",
                "require_budget_zone": "yellow",
                "min_rewinds_before_breakthrough": 2,
                "max_panels_per_epic": 5,
                "max_breakthroughs_per_epic": 4,
                "allowed_methodologies": ["breakthrough-discovery", "dialectical-panel", "rigorous-design-loop"],
            },
        }
    }
    tight_mp = {
        "autopilot": {
            "cognitive_methodologies": {
                "mode": "recommend_only",
                "require_budget_zone": "green",
                "min_rewinds_before_breakthrough": 4,
                "max_panels_per_epic": 1,
                "max_breakthroughs_per_epic": 2,
                "allowed_methodologies": ["dialectical-panel", "rigorous-design-loop"],
            }
        }
    }
    clamped = eos_config.load_autopilot_config(repo_cfg, master_policy=tight_mp)["cognitive_methodologies"]
    assert clamped["mode"] == "recommend_only"
    assert clamped["require_budget_zone"] == "green"
    assert clamped["min_rewinds_before_breakthrough"] == 4
    assert clamped["max_panels_per_epic"] == 1
    assert clamped["max_breakthroughs_per_epic"] == 2
    assert clamped["allowed_methodologies"] == ["dialectical-panel", "rigorous-design-loop"]

    # Master policy cannot loosen off -> auto_spawn or raise caps or widen allowed_methodologies
    strict_repo = {
        "autopilot": {
            "cognitive_methodologies": {
                "mode": "off",
                "require_budget_zone": "green",
                "min_rewinds_before_breakthrough": 5,
                "max_panels_per_epic": 1,
                "max_breakthroughs_per_epic": 0,
                "allowed_methodologies": ["dialectical-panel"],
            }
        }
    }
    loose_mp = {
        "autopilot": {
            "cognitive_methodologies": {
                "mode": "auto_spawn",
                "require_budget_zone": "red",
                "min_rewinds_before_breakthrough": 1,
                "max_panels_per_epic": 10,
                "max_breakthroughs_per_epic": 10,
                "allowed_methodologies": ["breakthrough-discovery", "dialectical-panel", "rigorous-design-loop"],
            }
        }
    }
    no_loosen = eos_config.load_autopilot_config(strict_repo, master_policy=loose_mp)["cognitive_methodologies"]
    assert no_loosen["mode"] == "off"
    assert no_loosen["require_budget_zone"] == "green"
    assert no_loosen["min_rewinds_before_breakthrough"] == 5
    assert no_loosen["max_panels_per_epic"] == 1
    assert no_loosen["max_breakthroughs_per_epic"] == 0
    assert no_loosen["allowed_methodologies"] == ["dialectical-panel"]


# ---------------------------------------------------------------------------
# 3. evaluate_cognitive_methodology_trigger()
# ---------------------------------------------------------------------------


def test_evaluate_cognitive_methodology_trigger_rules_and_gates(tmp_path: Path) -> None:
    repo = _init_min_repo(tmp_path, "trig_repo")

    # Default recommend_only: breakthrough-discovery on negative_memory_count >= 2
    res_neg = eos_config.evaluate_cognitive_methodology_trigger(
        repo,
        card_meta={"id": "S1-01", "title": "Fix lease race"},
        negative_memory_count=2,
        budget_zone="green",
    )
    assert res_neg["mode"] == "recommend_only"
    assert res_neg["should_recommend"] is True
    assert res_neg["should_auto_spawn"] is False
    assert res_neg["recommended_blueprint"] == "breakthrough-discovery"
    assert res_neg["blocked_reason"] is None
    assert any("negative_memory_count>=2" in r for r in res_neg["trigger_reasons"])

    # Breakthrough also triggers on status=blocked or stuck tag
    res_blocked = eos_config.evaluate_cognitive_methodology_trigger(
        repo,
        card_meta={"id": "S1-02", "status": "blocked"},
    )
    assert res_blocked["should_recommend"] is True
    assert res_blocked["recommended_blueprint"] == "breakthrough-discovery"

    res_stuck = eos_config.evaluate_cognitive_methodology_trigger(
        repo,
        card_meta={"id": "S1-03", "tags": ["stuck"]},
    )
    assert res_stuck["should_recommend"] is True
    assert res_stuck["recommended_blueprint"] == "breakthrough-discovery"

    # Dialectical panel triggers on panel/debate/consensus/spec-review tags
    for ptag in ("panel", "debate", "consensus", "spec-review"):
        res_panel = eos_config.evaluate_cognitive_methodology_trigger(
            repo,
            card_meta={"id": "S1-04", "tags": [ptag]},
        )
        assert res_panel["should_recommend"] is True
        assert res_panel["recommended_blueprint"] == "dialectical-panel"
        assert res_panel["should_auto_spawn"] is False

    # auto_spawn enabled in green zone -> should_auto_spawn is True
    auto_cfg = {"autopilot": {"cognitive_methodologies": {"mode": "auto_spawn", "require_budget_zone": "green"}}}
    res_green = eos_config.evaluate_cognitive_methodology_trigger(
        repo,
        card_meta={"id": "S1-05", "tags": ["panel"]},
        budget_zone="green",
        config=auto_cfg,
    )
    assert res_green["mode"] == "auto_spawn"
    assert res_green["should_recommend"] is True
    assert res_green["should_auto_spawn"] is True
    assert res_green["recommended_blueprint"] == "dialectical-panel"
    assert res_green["blocked_reason"] is None

    # auto_spawn strictly blocked in yellow/amber/orange/red budget zones
    for bad_zone in ("yellow", "amber", "orange", "red", "unknown"):
        res_bz = eos_config.evaluate_cognitive_methodology_trigger(
            repo,
            card_meta={"id": "S1-05", "tags": ["debate"]},
            budget_zone=bad_zone,
            config=auto_cfg,
        )
        assert res_bz["should_recommend"] is True
        assert res_bz["should_auto_spawn"] is False
        assert res_bz["blocked_reason"] is not None

    # Epic caps block auto_spawn when reached
    res_panel_cap = eos_config.evaluate_cognitive_methodology_trigger(
        repo,
        card_meta={"id": "S1-06", "tags": ["consensus"]},
        budget_zone="green",
        existing_panels_in_epic=2,
        config=auto_cfg,
    )
    assert res_panel_cap["should_auto_spawn"] is False
    assert "max_panels_per_epic_reached" in str(res_panel_cap["blocked_reason"])

    res_bt_cap = eos_config.evaluate_cognitive_methodology_trigger(
        repo,
        card_meta={"id": "S1-07", "status": "blocked"},
        budget_zone="green",
        existing_breakthroughs_in_epic=2,
        config=auto_cfg,
    )
    assert res_bt_cap["should_auto_spawn"] is False
    assert "max_breakthroughs_per_epic_reached" in str(res_bt_cap["blocked_reason"])

    # mode: off stays completely silent
    off_cfg = {"autopilot": {"cognitive_methodologies": {"mode": "off"}}}
    res_off = eos_config.evaluate_cognitive_methodology_trigger(
        repo,
        card_meta={"id": "S1-08", "status": "blocked", "tags": ["panel", "stuck"]},
        negative_memory_count=5,
        budget_zone="green",
        config=off_cfg,
    )
    assert res_off["mode"] == "off"
    assert res_off["should_recommend"] is False
    assert res_off["should_auto_spawn"] is False
    assert res_off["recommended_blueprint"] is None
    assert res_off["trigger_reasons"] == []


# ---------------------------------------------------------------------------
# 4. StartupContextMiddleware negative_memory_count & trigger wiring
# ---------------------------------------------------------------------------


def test_startup_context_middleware_propagates_negative_memory_to_recommend_and_trigger(tmp_path: Path) -> None:
    repo = _init_min_repo(tmp_path, "ctx_neg_repo")
    ledger = eos_autopilot_kernel.ResultsLedger(repo)
    ledger.record_outcome(
        "loss",
        card_uid="EPIC_001_CM/S1-01",
        card_id="S1-01",
        epic_id="EPIC_001_CM",
        summary="Attempt 1 rewound: lock contention",
        tags=["rewind", "negative_memory"],
    )
    ledger.record_outcome(
        "loss",
        card_uid="EPIC_001_CM/S1-01",
        card_id="S1-01",
        epic_id="EPIC_001_CM",
        summary="Attempt 2 rewound: deadlock on retry",
        tags=["rewind", "negative_memory"],
    )

    mw = eos_autopilot_kernel.StartupContextMiddleware(repo, max_long_term_hints=6, max_total_chars=8000)
    pkt = mw.build_context(
        active_card={
            "id": "S1-01",
            "uid": "EPIC_001_CM/S1-01",
            "epic_id": "EPIC_001_CM",
            "title": "Fix distributed lock contention",
            "status": "in_progress",
            "scope": "Resolve contention cleanly",
        },
        active_epic={"id": "EPIC_001_CM", "title": "Cognitive Methodologies"},
        ledger=ledger,
    )

    rec_ids = [r["id"] for r in pkt["methodology_recommendations"]]
    assert "blueprint:breakthrough-discovery" in rec_ids, rec_ids

    trig = pkt["cognitive_methodology_trigger"]
    assert trig["mode"] == "recommend_only"
    assert trig["should_recommend"] is True
    assert trig["should_auto_spawn"] is False
    assert trig["recommended_blueprint"] == "breakthrough-discovery"
    assert "## Cognitive Methodology Trigger ($0)" in pkt["rendered_prompt"]
    assert "epic.py blueprint apply breakthrough-discovery --epic specs/EPIC_001_CM" in pkt["rendered_prompt"]

    # Panel-tagged card surfaces /eos-panel & dialectical-panel trigger hint
    pkt_panel = mw.build_context(
        active_card={
            "id": "S1-02",
            "uid": "EPIC_001_CM/S1-02",
            "epic_id": "EPIC_001_CM",
            "title": "Architecture trade-off review",
            "status": "todo",
            "tags": ["panel", "consensus"],
        },
        active_epic={"id": "EPIC_001_CM", "title": "Cognitive Methodologies"},
        ledger=eos_autopilot_kernel.ResultsLedger(repo),
    )
    trig_p = pkt_panel["cognitive_methodology_trigger"]
    assert trig_p["should_recommend"] is True
    assert trig_p["recommended_blueprint"] == "dialectical-panel"
    assert "## Cognitive Methodology Trigger ($0)" in pkt_panel["rendered_prompt"]
    assert "epic.py blueprint apply dialectical-panel --epic specs/EPIC_001_CM" in pkt_panel["rendered_prompt"]
    assert "/eos-panel" in pkt_panel["rendered_prompt"]

    # When mode is off, trigger stays silent and prompt omits the trigger block
    repo_off = _init_min_repo(
        tmp_path,
        "ctx_off_repo",
        extra_cfg={"autopilot": {"enabled": True, "cognitive_methodologies": {"mode": "off"}}},
    )
    pkt_off = eos_autopilot_kernel.StartupContextMiddleware(repo_off).build_context(
        active_card={"id": "S1-01", "uid": "EPIC_001_CM/S1-01", "title": "Fix lock", "status": "blocked"},
        active_epic={"id": "EPIC_001_CM", "title": "Off test"},
        ledger=ledger,
    )
    assert pkt_off["cognitive_methodology_trigger"]["mode"] == "off"
    assert pkt_off["cognitive_methodology_trigger"]["should_recommend"] is False
    assert "## Cognitive Methodology Trigger ($0)" not in pkt_off["rendered_prompt"]
