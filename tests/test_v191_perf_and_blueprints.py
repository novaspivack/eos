"""Regression tests for S2-04: streams.py Tier 0/1 speedups, paper_trail hygiene,
pyproject.toml packaging, all 23 templates / 14 blueprints / 9 mandates, and handbook links.
"""

from __future__ import annotations

import cProfile
import json
import os
import pstats
import re
import shutil
import statistics
import sys
import threading
import time
import types
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

import epic  # noqa: E402
import cns_blueprints  # noqa: E402
import cns_config  # noqa: E402
import cns_mandates  # noqa: E402
import paper_trail  # noqa: E402
import streams  # noqa: E402
import test_readme_and_quickstart as rq_helpers  # noqa: E402


def _build_synthetic_repo(
    root: Path,
    *,
    num_epics: int = 50,
    cards_per_epic: int = 10,
    with_private: bool = False,
) -> Path:
    (root / "eos").mkdir(parents=True, exist_ok=True)
    cfg_txt = (
        "repo_id: syn-perf\n"
        "tool_path: eos/epic.py\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
    )
    if with_private:
        cfg_txt += (
            "streams:\n"
            "  - id: epics\n"
            "    title: Epics\n"
            "    kind: epics_dir\n"
            "    path: specs\n"
            "    private: false\n"
            "  - id: secret-ops\n"
            "    title: Secret Ops\n"
            "    kind: epics_dir\n"
            "    path: internal/private-epics\n"
            "    private: true\n"
        )
    (root / "eos" / "cns_repo_config.yaml").write_text(cfg_txt, encoding="utf-8")

    specs = root / "specs"
    specs.mkdir(parents=True, exist_ok=True)
    for e in range(1, num_epics + 1):
        ep = specs / f"EPIC_{e:03d}_SYN"
        (ep / "_eos" / "work").mkdir(parents=True, exist_ok=True)
        (ep / "_eos" / "generated").mkdir(parents=True, exist_ok=True)
        (ep / "_eos" / "EPIC.md").write_text(
            f"---\nid: EPIC_{e:03d}_SYN\ntitle: Synthetic Epic {e}\n---\n# Synthetic Epic {e}\n",
            encoding="utf-8",
        )
        (ep / "_eos" / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")
        (ep / "_eos" / "OWNER_INBOX.md").write_text("", encoding="utf-8")
        (ep / "_eos" / "STATE.md").write_text("Last checkpoint: **2026-12-01 10:00**\n", encoding="utf-8")
        for c in range(1, cards_per_epic + 1):
            st = "done" if c <= 4 else ("in_progress" if c <= 6 else "todo")
            dep = f"S1-{c - 1:02d}" if c > 1 else ""
            deps_yaml = f"depends_on: [{dep}]\n" if dep else "depends_on: []\n"
            vis_line = "visibility: private\n" if (with_private and e == 1 and c == 1) else ""
            (ep / "_eos" / "work" / f"S1-{c:02d}.md").write_text(
                f"---\nid: S1-{c:02d}\ntitle: Card {c}\nstage: S1\nstatus: {st}\n"
                f"{deps_yaml}{vis_line}created: \"2026-12-01\"\nupdated: \"2026-12-02\"\n---\n\n"
                f"## Scope\nWork {c}\n",
                encoding="utf-8",
            )

    if with_private:
        priv_ep = root / "internal" / "private-epics" / "EPIC_900_PRV"
        (priv_ep / "_eos" / "work").mkdir(parents=True, exist_ok=True)
        (priv_ep / "_eos" / "EPIC.md").write_text(
            "---\nid: EPIC_900_PRV\ntitle: Private Stream Epic\n---\n# Private\n",
            encoding="utf-8",
        )
        (priv_ep / "_eos" / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")
        (priv_ep / "_eos" / "OWNER_INBOX.md").write_text("", encoding="utf-8")
        (priv_ep / "_eos" / "STATE.md").write_text("", encoding="utf-8")
        (priv_ep / "_eos" / "work" / "S1-01.md").write_text(
            "---\nid: S1-01\ntitle: Secret Task\nstage: S1\nstatus: todo\ndepends_on: []\n---\n\n## Scope\nSecret\n",
            encoding="utf-8",
        )
    return root


# ---------------------------------------------------------------------------
# 1. streams.py Tier 0/1 Speedup, Parity & Cache Invalidation
# ---------------------------------------------------------------------------


def test_streams_cold_50x500_eliminates_config_and_module_call_storms(tmp_path: Path) -> None:
    repo = _build_synthetic_repo(tmp_path / "syn50", num_epics=50, cards_per_epic=10)

    times_ms: list[float] = []
    snap: dict = {}
    for _ in range(3):
        streams.clear_caches()
        cns_config.clear_module_hook_cache()
        t0 = time.perf_counter()
        snap = streams.collect_repo_snapshot(repo, lite=False)
        times_ms.append((time.perf_counter() - t0) * 1000.0)

    assert len(snap["epics"]) == 50
    assert len(snap["items"]) == 500
    budget_ms = 3500.0 if os.environ.get("CI") else 2000.0
    assert statistics.median(times_ms) < budget_ms, f"Cold 50x500 snapshot too slow: {times_ms} (budget < {budget_ms}ms)"

    # Verify cProfile call counts to underlying cns_config functions are O(1), not O(2000+)
    streams.clear_caches()
    cns_config.clear_module_hook_cache()
    orig_load_cfg = cns_config.load_repo_config
    orig_enabled_mods = cns_config.enabled_modules
    orig_hooks_by_name = cns_config.module_hooks_by_name

    pr = cProfile.Profile()
    pr.enable()
    streams.collect_repo_snapshot(repo, lite=False)
    pr.disable()

    ps = pstats.Stats(pr)
    counts_by_name: dict[str, int] = {}
    for (_fn, _line, func_name), stats_tuple in ps.stats.items():
        counts_by_name[func_name] = counts_by_name.get(func_name, 0) + stats_tuple[0]

    assert counts_by_name.get("load_repo_config", 0) <= 10
    assert counts_by_name.get("enabled_modules", 0) <= 10
    assert counts_by_name.get("module_hooks_by_name", 0) <= 10

    # Ensure scoped patch was cleanly restored after return
    assert cns_config.load_repo_config is orig_load_cfg
    assert cns_config.enabled_modules is orig_enabled_mods
    assert cns_config.module_hooks_by_name is orig_hooks_by_name


def test_streams_snapshot_parity_privacy_fresh_invalidation_and_thread_isolation(tmp_path: Path) -> None:
    repo_a = _build_synthetic_repo(tmp_path / "repo_a", num_epics=4, cards_per_epic=5, with_private=True)
    repo_b = _build_synthetic_repo(tmp_path / "repo_b", num_epics=2, cards_per_epic=3, with_private=False)

    streams.clear_caches()
    snap_all = streams.collect_repo_snapshot(repo_a, exclude_private=False, lite=True)
    snap_pub = streams.collect_repo_snapshot(repo_a, exclude_private=True, lite=True)

    assert len(snap_all["epics"]) == 5  # 4 public + 1 private stream epic
    assert len(snap_pub["epics"]) == 4  # private stream epic excluded
    pub_uids = {it["uid"] for it in snap_pub["items"]}
    assert "EPIC_001_SYN/S1-01" not in pub_uids  # card-level visibility: private excluded
    assert "EPIC_900_PRV/S1-01" not in pub_uids

    # Edit cns_repo_config.yaml between calls WITHOUT calling clear_caches() -> zero stale cross-call state
    (repo_b / "eos" / "cns_repo_config.yaml").write_text(
        "repo_id: syn-perf\ntool_path: eos/epic.py\nsite:\n  title: Freshly Updated Title\n",
        encoding="utf-8",
    )
    snap_b = streams.collect_repo_snapshot(repo_b, lite=True)
    assert snap_b["meta"]["repo_name"] == "Freshly Updated Title"

    # Concurrent threads on separate repos produce isolated results and restore patches cleanly
    results: dict[str, dict] = {}
    errors: list[BaseException] = []

    def _run(label: str, target: Path) -> None:
        try:
            results[label] = streams.collect_repo_snapshot(target, exclude_private=True, lite=True)
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    t1 = threading.Thread(target=_run, args=("a", repo_a))
    t2 = threading.Thread(target=_run, args=("b", repo_b))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert not errors
    assert len(results["a"]["epics"]) == 4
    assert len(results["b"]["epics"]) == 2


# ---------------------------------------------------------------------------
# 2. paper_trail.scope_problems & pyproject.toml Hygiene
# ---------------------------------------------------------------------------


def test_paper_trail_scope_problems_without_and_with_adapter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ep_dir = tmp_path / "EPIC_001_PAP"
    ep_dir.mkdir(parents=True)
    data = {"historical_cases": [{"id": "HIST-01"}]}

    # Ensure absent optional paper_reconcile does not crash with ModuleNotFoundError
    monkeypatch.delitem(sys.modules, "paper_reconcile", raising=False)
    assert paper_trail.scope_problems(ep_dir, data) == []

    # Fallback local manifest detection (positive & negative)
    manifest = ep_dir / "_eos" / "paper_changes" / "collection_ids.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(["HIST-01", "HIST-02"]), encoding="utf-8")
    assert paper_trail.scope_problems(ep_dir, data) == ["UNRECONCILED_NEW_RECORD: HIST-02"]

    manifest.write_text(json.dumps({"not_ids": 1}), encoding="utf-8")
    assert paper_trail.scope_problems(ep_dir, data)[0].startswith("INVALID_COLLECTION_IDS_MANIFEST:")

    manifest.write_text("{corrupt", encoding="utf-8")
    assert paper_trail.scope_problems(ep_dir, data)[0].startswith("UNREADABLE_COLLECTION_IDS_MANIFEST:")

    # Optional paper_reconcile adapter when installed
    fake_mod = types.ModuleType("paper_reconcile")
    fake_mod.collection_ids = lambda _root: ["HIST-01", "HIST-03"]  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "paper_reconcile", fake_mod)
    assert paper_trail.scope_problems(ep_dir, data) == ["UNRECONCILED_NEW_RECORD: HIST-03"]


def test_pyproject_toml_pyyaml_and_windows_classifier() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"PyYAML>=6.0.4,<7"' in text
    assert '"Operating System :: Microsoft :: Windows"' in text


# ---------------------------------------------------------------------------
# 3. All 23 Card Templates, 14 Blueprints & 9 Mandate Templates
# ---------------------------------------------------------------------------


def test_all_23_card_templates_14_blueprints_and_9_mandates_valid(tmp_path: Path) -> None:
    tpls = cns_blueprints.list_card_templates()
    assert len(tpls) == 28
    tpl_by_name = {t["name"]: t for t in tpls}

    assert tpl_by_name["autoresearch-run"]["required_modules"] == ["experiments"]
    for name in ("lean-audit", "lean-sorry-fill"):
        raw = yaml.safe_load((FRAMEWORK / "cns_templates" / "cards" / f"{name}.yaml").read_text(encoding="utf-8"))
        assert raw["recommended_modules"] == ["lean"]

    # autoresearch-run rejects repos lacking the experiments module
    plain_repo = tmp_path / "plain_tpl"
    plain_repo.mkdir()
    (plain_repo / "eos").mkdir()
    (plain_repo / "eos" / "cns_repo_config.yaml").write_text("repo_id: plain\n", encoding="utf-8")
    cns_config.clear_module_hook_cache()
    with pytest.raises(cns_blueprints.BlueprintError, match="experiments"):
        cns_blueprints.render_card_from_template("autoresearch-run", repo_root=plain_repo)

    # Strengthened templates render cleanly with zero leftover {{var}} tokens
    for tpl_name in ("human-gate", "ui-showcase-deck", "cross-seam-hunt", "lean-audit", "lean-sorry-fill"):
        rendered = cns_blueprints.render_card_from_template(tpl_name, repo_root=plain_repo)
        assert "{{" not in rendered["title"] and "{{" not in rendered["scope"]
        assert len(rendered["scope"]) >= 250

    bps = cns_blueprints.list_blueprints()
    assert len(bps) == 24
    bp_by_name = {b["name"]: b for b in bps}
    assert "knowledge-curator-loop" in bp_by_name
    assert "evaluator-optimizer" in bp_by_name

    for bp in bps:
        raw_bp = cns_blueprints.load_blueprint(bp["name"])
        cards = raw_bp["cards"]
        keys = {c["key"] for c in cards}
        assert len(keys) == len(cards)
        for c in cards:
            for dep in c.get("depends_on") or []:
                assert dep in keys, f"Blueprint {bp['name']} card {c['key']} has unknown dep {dep}"
            if c.get("template"):
                assert c["template"] in tpl_by_name

    # Validate all 9 mandate templates against cns_mandates linter
    mandate_files = sorted((FRAMEWORK / "cns_templates" / "mandates").glob("*.yaml"))
    assert len(mandate_files) == 9
    primary_count = 0
    for mf in mandate_files:
        doc = yaml.safe_load(mf.read_text(encoding="utf-8"))
        assert isinstance(doc, dict)
        assert len(doc.get("dials") or {}) == 8
        assert len(doc.get("rules") or []) >= 4
        if doc.get("preset_group") == "guided_primary":
            primary_count += 1
        lint = cns_mandates.lint_policy(doc)
        assert lint["ok"] is True, f"Mandate {mf.name} lint errors: {lint['errors']}"
    assert primary_count == 3


# ---------------------------------------------------------------------------
# 4. Handbook Links, Anchors & Freshness
# ---------------------------------------------------------------------------


def test_all_40_handbooks_links_anchors_and_counts_clean() -> None:
    hb_dir = ROOT / "docs" / "handbooks"
    md_files = sorted(hb_dir.glob("*.md"))
    assert len(md_files) == 47  # README.md + 46 handbooks

    broken_links: list[tuple[str, str]] = []
    broken_anchors: list[tuple[str, str]] = []
    missing_related: list[str] = []

    for p in md_files:
        txt = p.read_text(encoding="utf-8")
        heads = rq_helpers._extract_headings(txt)
        slugs = {s for _, _, s, _ in heads}
        if p.name != "README.md":
            has_rel = any(
                "related" in t.lower()
                for lvl, t, _, _ in heads
                if lvl == 2
            )
            if not has_rel:
                missing_related.append(p.name)
        for _lbl, tgt in rq_helpers._extract_markdown_links(txt):
            if tgt.startswith(("http://", "https://", "mailto:")):
                continue
            if tgt.startswith("#"):
                if tgt[1:] not in slugs:
                    broken_anchors.append((p.name, tgt))
                continue
            path_part = tgt.split("#", 1)[0]
            resolved = (p.parent / path_part).resolve()
            if not resolved.exists():
                broken_links.append((p.name, tgt))

    assert not missing_related, f"Handbooks missing ## Related section: {missing_related}"
    assert not broken_links, f"Broken handbook relative links: {broken_links}"
    assert not broken_anchors, f"Broken handbook #anchors: {broken_anchors}"

    readme_hb = (hb_dir / "README.md").read_text(encoding="utf-8")
    assert "RELEASE_PLAYBOOK.md" in readme_hb

    tbd_hb = (hb_dir / "TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md").read_text(encoding="utf-8")
    assert "All 28 Built-In Card Templates" in tbd_hb
    assert "All 24 Built-In Loop Blueprints" in tbd_hb
    assert "9 built-in mandate templates" in tbd_hb
    assert "knowledge-curator-loop" in tbd_hb
    assert "evaluator-optimizer" in tbd_hb
    assert "product-onramp" in tbd_hb
    assert "breakthrough-discovery" in tbd_hb
    assert "dialectical-panel" in tbd_hb
    assert "decision-gate" in tbd_hb

    perf_hb = (hb_dir / "HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md").read_text(encoding="utf-8")
    assert "`28` templates, `24` loop blueprints (`19` engineering + `5` vertical), `13` optional specialist personas, and `9` mandate presets" in perf_hb

    design_hb = (hb_dir / "RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md").read_text(encoding="utf-8")
    assert "17 `/cns*` slash commands" in design_hb
