"""Regression tests for EPIC_046_CHN S1-03:
- 5 non-engineering vertical starter blueprints (category filtering, verified personas, custom: true stream_presets, PRIV-06 local_private routing, strict symlinks)
- Pull-based $0 Strategy Digest (`build_strategy_digest`, PRIV-06 repo_private/local_private isolation, local-only 0o600 write guard, bounded line/token ceilings, _discover_epics EPIC.md hardening)
- v2.3.0 polish (portable.md, EPIC_DEVELOPMENT_DISCIPLINE.md, FAST_SECONDS = 8.0)
"""

from __future__ import annotations

import ast
import math
import os
import re
import stat
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_blueprints  # noqa: E402
import cns_config  # noqa: E402
import cns_digest  # noqa: E402
import epic as epic_mod  # noqa: E402
import streams as streams_mod  # noqa: E402

VERTICAL_SLUGS: tuple[str, ...] = (
    "solo-founder",
    "research-desk",
    "agency-multi-client",
    "operations-triage",
    "growth-and-content",
)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.setenv("CNS_MASTER_POLICY_PATH", str(fake_home / ".cns" / "master_policy.yaml"))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    epic_mod.clear_path_caches()
    epic_mod.clear_repo_config_cache()
    streams_mod.clear_caches()
    return fake_home


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _init_repo(
    tmp_path: Path,
    name: str = "demo",
    *,
    posture: str = "public",
    init_git: bool = True,
) -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    if init_git:
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "user.name", "Tester")
        _git(repo, "config", "user.email", "tester@example.com")
    (repo / ".gitignore").write_text(
        ".cns-local/\n.cns-board/\n.cns-site/\ncns/cns_local_streams.yaml\n"
        ".eos-local/\n.eos-board/\n.eos-site/\neos/cns_local_streams.yaml\n",
        encoding="utf-8",
    )
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump(
            {
                "repo_id": f"test-{name}",
                "tool_path": "cns/epic.py",
                "privacy": {"repo_posture": posture},
                "worktree": {"enabled": False},
                "validate": {"worktree_check": False},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Test Epic", light=True)
    if init_git:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "initial")
    return repo, ep_dir


# ---------------------------------------------------------------------------
# 1. Vertical Starter Blueprints & Safe Stream/Persona Wiring
# ---------------------------------------------------------------------------


def test_five_vertical_blueprints_category_filtering_personas_and_brand_hygiene() -> None:
    all_bps = cns_blueprints.list_blueprints()
    eng_bps = cns_blueprints.list_blueprints(category="engineering")
    vert_bps = cns_blueprints.list_blueprints(category="vertical")

    assert len(eng_bps) == 19
    assert len(vert_bps) == 5
    assert len(all_bps) == len(eng_bps) + len(vert_bps)
    assert {b["name"] for b in vert_bps} == set(VERTICAL_SLUGS)
    assert all(b["category"] == "engineering" for b in eng_bps)
    assert all(b["category"] == "vertical" for b in vert_bps)

    with pytest.raises(cns_blueprints.BlueprintError, match="Invalid blueprint category"):
        cns_blueprints.list_blueprints(category="unknown_cat")

    verified_personas = {p["name"] for p in cns_blueprints.list_persona_templates()}
    assert len(verified_personas) >= 9

    for slug in VERTICAL_SLUGS:
        yml_path = FRAMEWORK / "cns_templates" / "blueprints" / f"{slug}.yaml"
        assert yml_path.is_file()
        raw_text = yml_path.read_text(encoding="utf-8")
        assert "epicos.dev" not in raw_text.lower()
        assert "agpl" not in raw_text.lower()
        assert not re.search(r"\bEOS\b", raw_text)

        bp = cns_blueprints.load_blueprint(slug)
        assert bp["category"] == "vertical"
        rec_personas = bp.get("recommended_personas") or []
        assert len(rec_personas) >= 2
        for p_slug in rec_personas:
            assert p_slug in verified_personas, f"{slug} references unknown persona {p_slug!r}"

        presets = bp.get("stream_presets") or []
        assert len(presets) >= 3
        for sp in presets:
            assert sp["custom"] is True
            assert sp["id"]
            assert sp["label"]
            assert sp["kind"]
            assert sp["path"]
            assert sp["stream_kind"] in ("delivery_epic", "standing_stream")


@pytest.mark.parametrize("slug", VERTICAL_SLUGS)
def test_vertical_blueprints_dry_run_apply_personas_and_preserve_specs_discovery(
    tmp_path: Path, slug: str
) -> None:
    repo, ep_dir = _init_repo(tmp_path, f"v_{slug}", posture="public")
    ep = epic_mod.load_epic(ep_dir)

    dry = cns_blueprints.apply_blueprint(
        ep,
        slug,
        epic_mod=epic_mod,
        dry_run=True,
        enable_personas=True,
        apply_streams=True,
    )
    assert dry["ok"] is True
    assert dry["dry_run"] is True
    assert len(dry["personas_to_enable"]) >= 2
    assert len(dry["streams_to_add"]) + len(dry["local_streams_to_add"]) >= 3
    assert not list(ep.work.glob("*.md"))

    res = cns_blueprints.apply_blueprint(
        ep,
        slug,
        epic_mod=epic_mod,
        dry_run=False,
        enable_personas=True,
        apply_streams=True,
    )
    assert res["ok"] is True
    assert len(res["created_ids"]) >= 4
    assert len(res["enabled_personas"]) >= 2

    epic_mod.render_epic(ep)
    rep = epic_mod.validate(ep, strict=True)
    assert rep.errors == [], f"{slug} strict validation failed: {rep.errors}"

    # Verify specs/ auto-discovery is NEVER disabled and privacy.repo_posture is untouched
    shared_cfg = yaml.safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert shared_cfg["privacy"]["repo_posture"] == "public"
    scfg = cns_config.load_streams_config(repo_root=repo)
    assert scfg["has_primary_streams"] is False
    snap = streams_mod.collect_repo_snapshot(repo, exclude_private=False, lite=True, epic_mod=epic_mod)
    assert any(e["id"] == "EPIC_001_TST" for e in snap["epics"])

    if slug == "agency-multi-client":
        assert "client-intake" in res["local_streams_added"]
        assert "client-intake" not in res["streams_added"]
        tracked_ids = {s["id"] for s in (shared_cfg.get("streams") or [])}
        assert "client-intake" not in tracked_ids
        local_path = repo / "cns" / "cns_local_streams.yaml"
        assert local_path.is_file()
        if os.name != "nt":
            assert stat.S_IMODE(local_path.stat().st_mode) == 0o600
        local_cfg = yaml.safe_load(local_path.read_text(encoding="utf-8"))
        local_by_id = {s["id"]: s for s in (local_cfg.get("streams") or [])}
        assert local_by_id["client-intake"]["visibility"] == "local_private"
        assert local_by_id["client-intake"]["private"] is True
        assert local_by_id["client-intake"]["custom"] is True


def test_apply_blueprint_default_zero_stream_tax_and_never_weakens_existing(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "zero_tax", posture="private_may_publish")
    ep = epic_mod.load_epic(ep_dir)

    # Default apply_streams=False touches zero stream configs
    res = cns_blueprints.apply_blueprint(ep, "solo-founder", epic_mod=epic_mod)
    assert res["ok"] is True
    assert "streams_added" not in res
    cfg_before = yaml.safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    assert "streams" not in cfg_before

    # Seed an existing private custom stream sharing id "roadmap" -> apply_streams must NOT weaken/overwrite it
    cfg_before["streams"] = [
        {
            "id": "roadmap",
            "title": "Existing Private Roadmap",
            "kind": "cns_epics",
            "path": ".cns-local/streams/roadmap",
            "custom": True,
            "private": True,
            "visibility": "local_private",
        }
    ]
    (repo / "cns" / "cns_repo_config.yaml").write_text(yaml.safe_dump(cfg_before, sort_keys=False), encoding="utf-8")

    ep2_dir = repo / "specs" / "EPIC_002_TST"
    epic_mod.init_epic(ep2_dir, "EPIC_002_TST", "Second Epic", light=True)
    ep2 = epic_mod.load_epic(ep2_dir)
    res2 = cns_blueprints.apply_blueprint(ep2, "solo-founder", epic_mod=epic_mod, apply_streams=True)
    assert "roadmap" in res2["streams_skipped"]
    assert "roadmap" not in res2["streams_added"]
    cfg_after = yaml.safe_load((repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8"))
    roadmap_entries = [s for s in cfg_after["streams"] if s["id"] == "roadmap"]
    assert len(roadmap_entries) == 1
    assert roadmap_entries[0]["visibility"] == "local_private"
    assert roadmap_entries[0]["private"] is True


def test_blueprints_reject_symlinks_and_missing_custom_true(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo(tmp_path, "sym_bp")
    ep = epic_mod.load_epic(ep_dir)

    outside_bp = tmp_path / "outside.yaml"
    outside_bp.write_text(
        "name: sym-bp\ntitle: Sym\ncards:\n  - key: a\n    stage: S1\n    title: A\n",
        encoding="utf-8",
    )
    bp_dir = repo / "cns" / "templates" / "blueprints"
    bp_dir.mkdir(parents=True, exist_ok=True)
    (bp_dir / "sym-bp.yaml").symlink_to(outside_bp)

    with pytest.raises(cns_blueprints.BlueprintError, match="symlink"):
        cns_blueprints.list_blueprints(repo_root=repo)
    with pytest.raises(cns_blueprints.BlueprintError, match="symlink"):
        cns_blueprints.load_blueprint("sym-bp", repo_root=repo)
    (bp_dir / "sym-bp.yaml").unlink()

    # Blueprint missing custom: true in stream_presets must fail validation
    (bp_dir / "bad-preset.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "bad-preset",
                "category": "vertical",
                "title": "Bad Preset",
                "stream_presets": [
                    {
                        "id": "custom-x",
                        "label": "Custom X",
                        "kind": "markdown_dir",
                        "path": "streams/custom-x",
                        "stream_kind": "standing_stream",
                    }
                ],
                "cards": [{"key": "a", "stage": "S1", "title": "A"}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(cns_blueprints.BlueprintError, match="custom: true"):
        cns_blueprints.load_blueprint("bad-preset", repo_root=repo)
    (bp_dir / "bad-preset.yaml").unlink()

    # Symlinked cns/cns_repo_config.yaml must be refused BEFORE creating any cards
    outside_cfg = tmp_path / "outside_cfg.yaml"
    outside_cfg.write_text("repo_id: evil\n", encoding="utf-8")
    real_cfg = repo / "cns" / "cns_repo_config.yaml"
    real_cfg.unlink()
    real_cfg.symlink_to(outside_cfg)

    with pytest.raises(cns_blueprints.BlueprintError, match="symlink"):
        cns_blueprints.apply_blueprint(ep, "solo-founder", epic_mod=epic_mod, apply_streams=True)
    assert not list(ep.work.glob("*.md"))


# ---------------------------------------------------------------------------
# 2. Pull-Based $0 Strategy Digest & PRIV-06 Isolation
# ---------------------------------------------------------------------------


def test_digest_zero_network_imports_and_no_shell_true() -> None:
    banned_roots = {"urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp"}
    src_path = FRAMEWORK / "cns_digest.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".", 1)[0] not in banned_roots
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".", 1)[0] not in banned_roots
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                    assert kw.value.value is not True


def test_strategy_digest_rollup_priv06_and_bare_dir_hardening(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep_dir = _init_repo(tmp_path, "strat_priv", posture="public")
    ep = epic_mod.load_epic(ep_dir)

    # Bare _cns/ directory without EPIC.md MUST be ignored by _discover_epics
    bare_dir = repo / "specs" / "BARE_ORPHAN" / "_cns" / "work"
    bare_dir.mkdir(parents=True, exist_ok=True)
    (bare_dir / "S1-99.md").write_text("---\nid: S1-99\ntitle: Orphan\nstatus: todo\n---\n", encoding="utf-8")

    # Public cards: 1 done, 1 blocked, 1 awaiting owner with prior attempt + secret + host path
    epic_mod.new_card(ep, "S1-01", "Public completed feature", "S1", status="done")
    epic_mod.new_card(
        ep,
        "S1-02",
        "Blocked migration step",
        "S1",
        status="blocked",
        scope="Blocked on /Users/alice/secret/repo with ghp_1234567890abcdef1234567890abcdef1234",
    )
    epic_mod.new_card(
        ep,
        "S1-03",
        "Owner pricing decision",
        "S3",
        status="todo",
        awaiting="owner",
        question="Approve tier pricing?",
    )
    c_path = ep_dir / "_cns" / "work" / "S1-02.md"
    c_path.write_text(
        c_path.read_text(encoding="utf-8")
        + "\n## Prior Attempt Summary (Do Not Repeat)\n- Never run destructive migration without backup\n",
        encoding="utf-8",
    )
    (ep_dir / "_cns" / "DECISIONS.md").write_text(
        "# Decisions\n\n## D-20261214-1 — Adopt atomic writes\n- **Date/Time (ET):** 2026-12-14 12:00\n",
        encoding="utf-8",
    )

    # Private cards & epics that MUST be excluded when exclude_private=True
    (ep_dir / "_cns" / "work" / "S1-04.md").write_text(
        "---\nid: S1-04\ntitle: Repo-private enterprise roadmap\nstage: S1\nstatus: blocked\nvisibility: repo_private\ndepends_on: []\n---\n\n## Scope\nConfidential roadmap\n",
        encoding="utf-8",
    )
    (ep_dir / "_cns" / "work" / "S1-05.md").write_text(
        "---\nid: S1-05\ntitle: Local-private founder note\nstage: S1\nstatus: done\nvisibility: local_private\ndepends_on: []\n---\n\n## Scope\nFounder note\n",
        encoding="utf-8",
    )

    priv_ep = repo / "specs" / "EPIC_900_PRV"
    epic_mod.init_epic(priv_ep, "EPIC_900_PRV", "Secret Repo-Private Epic", light=True)
    ep_md = priv_ep / "_cns" / "EPIC.md"
    ep_md.write_text(
        ep_md.read_text(encoding="utf-8").replace("---\n", "---\nvisibility: repo_private\n", 1),
        encoding="utf-8",
    )
    epic_mod.new_card(epic_mod.load_epic(priv_ep), "S1-01", "Confidential M&A dossier", "S1", status="blocked")

    # Rewind lesson on public card
    rw_dir = repo / ".cns-local" / "attempts" / "EPIC_001_TST" / "S1-02"
    rw_dir.mkdir(parents=True, exist_ok=True)
    (rw_dir / "epoch_1.json").write_text(
        '{"claim_epoch": 1, "failure_category": "test_fail", "reason": "Avoid stale cache"}',
        encoding="utf-8",
    )

    # Mock optional cns_followon and cns_chain modules cleanly
    fake_fo = types.ModuleType("cns_followon")
    fake_fo.list_followons = lambda _rr, **_kw: [  # type: ignore[attr-defined]
        {
            "id": "FO-1",
            "kind": "explicit",
            "severity": "P1",
            "status": "open",
            "title": "Public untrusted followon",
            "trust_tier": "untrusted_runner_stdout",
            "created_by": "runner-1",
            "visibility": "public",
            "source_epic": "EPIC_001_TST",
            "source_card": "S1-01",
        },
        {
            "id": "FO-2",
            "kind": "decision",
            "severity": "P0",
            "status": "open",
            "title": "Secret commercial pricing decision",
            "trust_tier": "local_self",
            "visibility": "repo_private",
            "source_epic": "EPIC_900_PRV",
            "source_card": "S1-01",
        },
    ]
    fake_ch = types.ModuleType("cns_chain")
    fake_ch.list_chains = lambda _rr, **_kw: [  # type: ignore[attr-defined]
        {"chain_id": "pub-wave", "title": "Public Wave", "status": "running", "mode": "background", "visibility": "public"},
        {"chain_id": "priv-wave", "title": "Secret Enterprise Wave", "status": "running", "mode": "background", "visibility": "local_private"},
    ]
    monkeypatch.setitem(sys.modules, "cns_followon", fake_fo)
    monkeypatch.setitem(sys.modules, "cns_chain", fake_ch)

    # Fixed clock matching DECISIONS.md date
    now_ep = 1797292800.0  # 2026-12-15T00:00:00Z
    res = cns_digest.build_strategy_digest(repo, days=7, exclude_private=True, now_epoch=now_ep)

    assert res["ok"] is True
    assert res["cost_usd"] == 0.0
    assert res["mode"] == "deterministic_zero_cost"
    assert res["written"] is False
    assert [e["epic_id"] for e in res["active_epics"]] == ["EPIC_001_TST"]
    assert not any(e["epic_id"] in ("BARE_ORPHAN", "EPIC_900_PRV") for e in res["active_epics"])

    md = res["markdown"]
    assert "Public completed feature" in md
    assert "Blocked migration step" in md
    assert "Owner pricing decision" in md
    assert "Adopt atomic writes" in md
    assert "Never run destructive migration without backup" in md
    assert "Avoid stale cache" in md
    assert "Public untrusted followon" in md
    assert "pub-wave" in md

    # Private items MUST NEVER leak
    for leaked in (
        "Repo-private enterprise roadmap",
        "Local-private founder note",
        "Secret Repo-Private Epic",
        "Confidential M&A dossier",
        "Secret commercial pricing decision",
        "Secret Enterprise Wave",
        "BARE_ORPHAN",
        "ghp_1234567890",
    ):
        assert leaked not in md


def test_strategy_digest_budget_truncation_and_write_privacy_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, ep_dir = _init_repo(tmp_path, "strat_guard", posture="public")
    ep = epic_mod.load_epic(ep_dir)
    for i in range(1, 35):
        epic_mod.new_card(
            ep,
            f"S1-{i:02d}",
            f"Long backlog work item number {i:02d} with extra context for budget truncation testing",
            "S1",
            status="blocked" if i <= 15 else "done",
        )

    # 1. Hard line & token ceilings
    capped = cns_digest.build_strategy_digest(repo, days=7, max_lines=20, max_tokens=200)
    assert capped["truncated"] is True
    assert capped["line_count"] <= 20
    assert capped["estimated_tokens"] <= 200
    assert math.ceil(len(capped["markdown"]) / 4) <= 200
    assert "_[truncated to budget:" in capped["markdown"]

    # 2. Default write=True writes atomically at 0o600 to .cns-local/STRATEGY_BRIEF.md
    written = cns_digest.build_strategy_digest(repo, days=1, write=True)
    target = repo / ".cns-local" / "STRATEGY_BRIEF.md"
    assert written["written"] is True
    assert written["out_path"] == str(target.resolve())
    assert target.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600

    # 3. On public / private_may_publish, refuse any tracked/non-local out_path
    for bad_out in ("specs/STRATEGY_BRIEF.md", "docs/STRATEGY_BRIEF.md", "STRATEGY_BRIEF.md", "_cns/brief.md", "../escape.md"):
        with pytest.raises(cns_digest.DigestValidationError):
            cns_digest.build_strategy_digest(repo, write=True, out_path=bad_out)

    # Unignored internal/private/ on a public Git repo MUST be refused (defense-in-depth).
    with pytest.raises(cns_digest.DigestValidationError, match="not ignored"):
        cns_digest.build_strategy_digest(repo, write=True, out_path="internal/private/brief.md")

    # Once internal/private/ is ignored by .gitignore, writing there is allowed on public repos.
    with (repo / ".gitignore").open("a", encoding="utf-8") as fh:
        fh.write("internal/private/\n")
    safe_priv = cns_digest.build_strategy_digest(repo, write=True, out_path="internal/private/brief.md")
    assert safe_priv["written"] is True
    assert (repo / "internal" / "private" / "brief.md").is_file()

    # 4. Symlinked out_path or parent refused
    outside = tmp_path / "outside_brief.md"
    outside.write_text("x", encoding="utf-8")
    (repo / ".cns-local" / "sym_brief.md").symlink_to(outside)
    with pytest.raises(cns_digest.DigestValidationError, match="symlink"):
        cns_digest.build_strategy_digest(repo, write=True, out_path=".cns-local/sym_brief.md")

    # 5. private_team allows non-private path when exclude_private=True, but refuses tracked path when exclude_private=False
    priv_repo, _ = _init_repo(tmp_path, "strat_team", posture="private_team")
    (priv_repo / "notes").mkdir(exist_ok=True)
    (priv_repo / "notes" / "tracked_brief.md").write_text("old", encoding="utf-8")
    _git(priv_repo, "add", "notes/tracked_brief.md")
    _git(priv_repo, "commit", "-qm", "track brief")

    ok_team = cns_digest.build_strategy_digest(priv_repo, write=True, out_path="notes/untracked_brief.md")
    assert ok_team["written"] is True
    with pytest.raises(cns_digest.DigestValidationError):
        cns_digest.build_strategy_digest(
            priv_repo, exclude_private=False, write=True, out_path="notes/tracked_brief.md"
        )
    with pytest.raises(cns_digest.DigestValidationError):
        cns_digest.build_strategy_digest(priv_repo, write=True, out_path="_cns/EPIC.md")

    # 6. Optional summarize=True fences <untrusted_external> and falls back cleanly on error
    import cns_llm_router  # noqa: PLC0415

    captured: dict[str, Any] = {}

    def _fake_router(_rr: Any, *, surface: str, system_prompt: str, prompt: str, **_kw: Any) -> Any:
        captured["surface"] = surface
        captured["prompt"] = prompt
        return types.SimpleNamespace(ok=True, status="ok", text="Executive summary.", cost_usd=0.002)

    monkeypatch.setattr(cns_llm_router, "route_llm_call", _fake_router)
    summ = cns_digest.build_strategy_digest(repo, days=1, summarize=True)
    assert summ["llm_summary_used"] is True
    assert summ["llm_summary"] == "Executive summary."
    assert captured["surface"] == "summarizer_and_digest"
    assert captured["prompt"].startswith("<untrusted_external>\n")
    assert captured["prompt"].endswith("\n</untrusted_external>")

    # 7. P2-4 regression: untrusted follow-on title is fenced exactly once (never double-fenced)
    import cns_followon  # noqa: PLC0415

    cns_followon.add_followon(
        repo,
        kind="implied",
        title="Untrusted single fence check",
        trust_tier="untrusted_runner_stdout",
        created_by="runner:codex",
    )
    dig_untrusted = cns_digest.build_strategy_digest(repo, days=7, exclude_private=True)
    matched = [
        item for item in dig_untrusted["open_followons"] if "Untrusted single fence check" in str(item.get("title") or "")
    ]
    assert len(matched) == 1
    assert matched[0]["fenced_title"].count("<untrusted_followon") == 1
    assert matched[0]["fenced_title"].count("</untrusted_followon>") == 1


# ---------------------------------------------------------------------------
# 3. v2.3.0 Polish Checks
# ---------------------------------------------------------------------------


def test_v230_polish_portable_footer_discipline_and_fast_seconds() -> None:
    portable_text = (FRAMEWORK / "footers" / "portable.md").read_text(encoding="utf-8")
    lines_p = portable_text.splitlines()
    assert "No command in SwarmCNS grants publication" in lines_p[3]
    assert not re.search(r"\bEOS\b", portable_text)

    disc_lines = (ROOT / "instructions" / "EPIC_DEVELOPMENT_DISCIPLINE.md").read_text(encoding="utf-8").splitlines()
    assert "most out of SwarmCNS" in disc_lines[2]
    assert not re.search(r"\bEOS\b", disc_lines[2])
    assert "card it in SwarmCNS" in disc_lines[188]
    assert not re.search(r"\bEOS\b", disc_lines[188])

    perf_text = (ROOT / "tests" / "test_v1101_perf_and_hook_fixes.py").read_text(encoding="utf-8")
    assert "FAST_SECONDS = 8.0" in perf_text
