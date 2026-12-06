"""Tests for Card Templates, 5 Loop Blueprints, and Zero-CDN UI Highlight Decks (EPIC_008_BPL S1-02..S2-01)."""

from __future__ import annotations

import base64
import json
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
import eos_showcase

# Minimal valid 1x1 transparent PNG bytes
_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def _init_repo(tmp_path: Path, name: str, *, modules: list[str] | None = None) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "dev@example.com"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Dev"], check=True, capture_output=True)
    eos_dir = repo / "eos"
    eos_dir.mkdir()
    cfg = (
        "repo_id: bp-test\n"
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
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic.init_epic(ep_dir, "EPIC_001_TST", "Blueprint Test Epic", light=True)
    return repo, ep_dir


def test_all_10_card_templates_and_5_blueprints_discovered() -> None:
    tpls = {t["name"] for t in eos_blueprints.list_card_templates()}
    expected_tpls = {
        "crucible",
        "formal-verify",
        "cold-eye-align",
        "cross-seam-hunt",
        "human-gate",
        "visual-qa",
        "ui-showcase-deck",
        "autoresearch-run",
        "lean-sorry-fill",
        "lean-audit",
    }
    assert expected_tpls.issubset(tpls)

    bps = {b["name"] for b in eos_blueprints.list_blueprints()}
    expected_bps = {
        "hardened-epic",
        "nested-program",
        "autoresearch",
        "lean-proof-campaign",
        "research-discovery",
    }
    assert expected_bps.issubset(bps)


def test_new_card_from_all_10_templates_passes_strict_validation(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    repo, ep_dir = _init_repo(tmp_path, "tpl_repo", modules=["experiments"])
    ep = epic.load_epic(ep_dir)

    templates = [
        ("S1-01", "crucible", ["topic=Auth Engine"]),
        ("S1-02", "formal-verify", ["target=Lock Machine"]),
        ("S1-03", "cold-eye-align", ["milestone=v1.0"]),
        ("S1-04", "cross-seam-hunt", ["subsystem=Cache Layer"]),
        ("S1-05", "human-gate", ["gate_name=Beta Launch"]),
        ("S1-06", "visual-qa", ["surface=Kanban"]),
        ("S1-07", "ui-showcase-deck", ["feature=Dashboard"]),
        ("EXP-01", "autoresearch-run", ["wave=2", "hypothesis=LR Schedule"]),
        ("S1-09", "lean-sorry-fill", ["lemma_name=MainLemma"]),
        ("S1-10", "lean-audit", ["target=MainGoal"]),
    ]
    for cid, tpl, var_args in templates:
        rc = epic.main(["new", cid, "--epic", str(ep_dir), "--template", tpl, *[x for v in var_args for x in ("--var", v)]])
        assert rc == 0

    cards, errs = epic.load_cards(ep)
    assert errs == []
    assert len(cards) == 10
    # human-gate sets awaiting: owner + question
    assert cards["S1-05"].meta["awaiting"] == "owner"
    assert "Beta Launch" in cards["S1-05"].meta["question"]
    assert "Auth Engine" in cards["S1-01"].title
    # autoresearch-run sets stage EXP and integer wave via CARD_SCHEMA coercion
    assert cards["EXP-01"].stage == "EXP"
    assert cards["EXP-01"].meta["wave"] == 2 and not isinstance(cards["EXP-01"].meta["wave"], bool)
    assert cards["EXP-01"].meta["metric_name"] == "val_loss"
    assert cards["EXP-01"].meta["metric_direction"] == "min"

    epic.render_epic(ep)
    rep = epic.validate(ep, strict=True)
    assert rep.errors == [], f"Unexpected validation errors: {rep.errors}"


def test_autoresearch_blueprint_apply_then_exp_evaluate_wave_1_end_to_end(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    eos_config.clear_module_hook_cache()
    repo, ep_dir = _init_repo(tmp_path, "bp_exp_e2e", modules=["experiments"])
    ep = epic.load_epic(ep_dir)

    res = eos_blueprints.apply_blueprint(
        ep,
        "autoresearch",
        epic_mod=epic,
        variables={"campaign": "LR Sweep", "wave": "1", "metric_name": "val_loss", "metric_direction": "min"},
    )
    assert res["ok"] is True
    assert "EXP-01" in res["created_ids"] and "EXP-02" in res["created_ids"]

    cards, errs = epic.load_cards(ep)
    assert errs == []
    for cid in ("EXP-01", "EXP-02"):
        assert cards[cid].stage == "EXP"
        assert cards[cid].meta.get("wave") == 1 and type(cards[cid].meta.get("wave")) is int
        assert cards[cid].meta.get("metric_name") == "val_loss"
        assert cards[cid].meta.get("metric_direction") == "min"

    # Mark baseline card S1-01 done before evaluating Wave 1 candidates
    assert epic.main(["claim", "S1-01", "--agent", "exp-runner", "--epic", str(ep_dir)]) == 0
    assert epic.main(["release", "S1-01", "--agent", "exp-runner", "--status", "done", "--note", "Baseline recorded", "--epic", str(ep_dir)]) == 0

    # Seed candidate measurements and verify `exp evaluate --wave 1` works immediately out of the box
    for cid, cand_val in (("EXP-01", "0.72"), ("EXP-02", "1.15")):
        p = ep.work / f"{cid}.md"
        txt = p.read_text(encoding="utf-8")
        p.write_text(
            txt.replace("created: ", f"baseline_value: 1.0\ncandidate_value: {cand_val}\ncreated: ", 1),
            encoding="utf-8",
        )

    capsys.readouterr()
    rc = epic.main(["exp", "evaluate", "--epic", str(ep_dir), "--wave", "1", "--json"])
    assert rc == 0
    eval_out = json.loads(capsys.readouterr().out)
    by_id = {r["card_id"]: r for r in eval_out["results"]}
    assert by_id["EXP-01"]["keep_decision"] == "keep"
    assert by_id["EXP-02"]["keep_decision"] == "discard"
    assert (ep.eos / "experiments" / "ledger.jsonl").is_file()

    epic.render_epic(ep)
    rep = epic.validate(ep, strict=True)
    assert rep.errors == []


def test_hardened_epic_blueprint_dry_run_and_atomic_apply_with_has_ui(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "bp_hardened")
    ep = epic.load_epic(ep_dir)

    # Dry run without has_ui omits ui_showcase_deck (7 cards)
    dry_no_ui = eos_blueprints.apply_blueprint(
        ep, "hardened-epic", epic_mod=epic, variables={"feature": "Billing", "has_ui": "false"}, dry_run=True
    )
    assert dry_no_ui["dry_run"] is True
    assert len(dry_no_ui["cards"]) == 7
    assert not list(ep.work.glob("*.md"))

    # Real apply with has_ui=true creates 8 cards atomically and passes validate --strict
    res = eos_blueprints.apply_blueprint(
        ep, "hardened-epic", epic_mod=epic, variables={"feature": "Billing UI", "has_ui": "true"}, dry_run=False
    )
    assert res["ok"] is True
    assert len(res["created_ids"]) == 8
    cards, _ = epic.load_cards(ep)
    assert len(cards) == 8
    assert any("Highlight Deck" in c.title for c in cards.values())
    assert any(c.meta.get("awaiting") == "owner" for c in cards.values())
    epic.render_epic(ep)
    rep = epic.validate(ep, strict=True)
    assert rep.errors == []


def test_module_gated_blueprints_fail_without_module_and_apply_with_module(tmp_path: Path) -> None:
    eos_config.clear_module_hook_cache()
    # Without required modules -> BlueprintError
    repo_plain, ep_plain_dir = _init_repo(tmp_path, "bp_plain")
    ep_plain = epic.load_epic(ep_plain_dir)
    for bp_name, req_mod in (
        ("autoresearch", "experiments"),
        ("lean-proof-campaign", "lean"),
        ("research-discovery", "theory"),
    ):
        with pytest.raises(eos_blueprints.BlueprintError, match=req_mod):
            eos_blueprints.apply_blueprint(ep_plain, bp_name, epic_mod=epic, dry_run=True)

    # With modules enabled -> all 4 remaining blueprints apply cleanly & validate
    for bp_name, mods in (
        ("nested-program", []),
        ("autoresearch", ["experiments"]),
        ("lean-proof-campaign", ["lean"]),
        ("research-discovery", ["theory"]),
    ):
        eos_config.clear_module_hook_cache()
        _, ep_d = _init_repo(tmp_path, f"bp_{bp_name}", modules=mods)
        ep = epic.load_epic(ep_d)
        res = eos_blueprints.apply_blueprint(ep, bp_name, epic_mod=epic)
        assert res["ok"] is True and len(res["created_ids"]) >= 5
        epic.render_epic(ep)
        rep = epic.validate(ep, strict=True)
        assert rep.errors == [], f"{bp_name} validation errors: {rep.errors}"


def test_blueprint_rejects_cycles_atomically_with_zero_writes(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "bp_cycle")
    local_bp_dir = repo / "eos" / "templates" / "blueprints"
    local_bp_dir.mkdir(parents=True)
    (local_bp_dir / "cyclic.yaml").write_text(
        "name: cyclic\n"
        "title: Cyclic Test\n"
        "cards:\n"
        "  - key: a\n"
        "    stage: S1\n"
        "    title: Card A\n"
        "    depends_on: [b]\n"
        "  - key: b\n"
        "    stage: S1\n"
        "    title: Card B\n"
        "    depends_on: [a]\n",
        encoding="utf-8",
    )
    ep = epic.load_epic(ep_dir)
    with pytest.raises(eos_blueprints.BlueprintError, match="cycle"):
        eos_blueprints.apply_blueprint(ep, "cyclic", epic_mod=epic)
    assert list(ep.work.glob("*.md")) == []


def test_showcase_deck_zero_cdn_xss_escaping_and_history_mode(tmp_path: Path) -> None:
    repo, ep1_dir = _init_repo(tmp_path, "showcase_repo")
    ep2_dir = repo / "specs" / "EPIC_002_UIX"
    epic.init_epic(ep2_dir, "EPIC_002_UIX", "Second UI Epic", light=True)

    ss1 = ep1_dir / "screenshots"
    ss1.mkdir()
    (ss1 / "01_S1-01_overview.png").write_bytes(_TINY_PNG)
    (ss1 / "captions.json").write_text(
        json.dumps({"01_S1-01_overview.png": {"caption": '</script><img src=x onerror=alert(1)> Overview', "card_id": "S1-01"}}),
        encoding="utf-8",
    )

    ss2 = ep2_dir / "screenshots"
    ss2.mkdir()
    (ss2 / "01_S2-01_kanban.png").write_bytes(_TINY_PNG)

    out_single = repo / ".eos-site" / "deck.html"
    res = eos_showcase.build_showcase_deck(epic_dir=ep1_dir, repo_root=repo, out_path=out_single)
    assert res["ok"] is True and res["slide_count"] == 1
    html_text = out_single.read_text(encoding="utf-8")

    # Zero CDN links, strict CSP, lightbox & keyboard nav present, raw </script> escaped
    assert "http://" not in html_text and "https://" not in html_text
    assert "Content-Security-Policy" in html_text
    assert "ArrowLeft" in html_text and "openLightbox" in html_text and "btnTheme" in html_text
    assert "</script><img src=x" not in html_text
    assert "\\u003c/script\\u003e" in html_text

    # Multi-epic --history mode aggregates both epics chronologically via CLI
    out_hist = repo / ".eos-site" / "history.html"
    rc = epic.main(["showcase", "build", "--history", "--repo", str(repo), "--out", str(out_hist)])
    assert rc == 0
    hist_html = out_hist.read_text(encoding="utf-8")
    assert "EPIC_001_TST" in hist_html and "EPIC_002_UIX" in hist_html


def test_p1_5_and_p1_7_template_key_facts_extra_meta_guards_and_control_stages(tmp_path: Path) -> None:
    import eos_control

    eos_config.clear_module_hook_cache()
    repo, ep_dir = _init_repo(tmp_path, "p15_repo", modules=["experiments"])
    # Give experiments module EXTRA_STAGES=("EXP",)
    (repo / "eos" / "modules" / "experiments" / "hooks.py").write_text(
        'EXTRA_STAGES = ("EXP",)\nCARD_SCHEMA = {"wave": "int", "score": "float"}\n',
        encoding="utf-8",
    )
    eos_config.clear_module_hook_cache()
    ep = epic.load_epic(ep_dir)

    # P1-5: key_facts placeholder replaced on templates & title newlines stripped
    rc = epic.main(["new", "S1-01", "--epic", str(ep_dir), "--template", "crucible", "--var", "topic=Core"])
    assert rc == 0
    txt = (ep.work / "S1-01.md").read_text(encoding="utf-8")
    assert "Template: crucible" in txt
    assert epic.PLACEHOLDER_KEY_FACTS not in txt

    # P1-5: forbidden lock/provenance keys in extra_meta rejected; invalid schema rejected; title newline stripped
    with pytest.raises(epic.EosError, match="protected runtime/provenance key"):
        epic.new_card(ep, "S1-02", "Bad", "S1", extra_meta={"created_by": "spoof"})
    with pytest.raises(epic.EosError, match="failed schema validation"):
        epic.new_card(ep, "EXP-01", "Bad schema", "EXP", extra_meta={"wave": "not-an-int"})
    p_clean = epic.new_card(ep, "EXP-02", "Line1\nLine2", "EXP", extra_meta={"wave": 2, "score": 0.42})
    cards, _ = epic.load_cards(ep)
    assert "\n" not in cards["EXP-02"].title
    assert cards["EXP-02"].meta["wave"] == 2 and cards["EXP-02"].meta["score"] == 0.42
    assert p_clean.is_file()

    # P1-7: eos_control._next_card_id_unlocked honors module EXTRA_STAGES (EXP -> EXP-03, not S1)
    assert eos_control._next_card_id_unlocked(ep, "EXP", epic, repo_root=repo) == "EXP-03"
