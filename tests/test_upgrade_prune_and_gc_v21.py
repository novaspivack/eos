"""Regression tests for EPIC_044_RGC (BUG-001-01, BUG-001-02, S1-03):

- BUG-001-01: Auto-pruning obsolete v1.x EOS framework files during ``install.py --upgrade``
  and ``cns doctor --fix`` (strictly preserving user configs/footers/custom files) +
  dual trusted manifest sync in ``install_global.py --upgrade``.
- BUG-001-02: Remediating post-upgrade hygiene warnings (``DOC-15`` pricing expansion,
  effort-suffix normalization, historical record repricing; ``DOC-02`` managed marker block
  refresh & historical prose exemption).
- S1-03: Shipped-Card Closeout & GC (``cns_gc.py``, ``DOC-21``, ``cmd_gc``, and rules/playbook/skill).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import cns_device  # noqa: E402
import cns_doctor  # noqa: E402
import cns_finops  # noqa: E402
import cns_finops_parsers  # noqa: E402
import cns_gc  # noqa: E402
import cns_trust  # noqa: E402
from cns_version import CNS_VERSION  # noqa: E402
import epic as epic_mod  # noqa: E402


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    return repo


def _seed_v110_repo(tmp_path: Path, name: str = "v110_repo") -> Path:
    repo = _init_git_repo(tmp_path, name)
    eos_dir = repo / "eos"
    eos_dir.mkdir()
    (eos_dir / "eos_templates").mkdir()
    (eos_dir / "site_assets").mkdir()
    (eos_dir / "footers").mkdir()

    legacy_files: dict[str, bytes] = {
        "epic.py": b"#!/usr/bin/env python3\n# v1.10.4 epic\n",
        "eos_security.py": b"# legacy v1.10.4 security\n",
        "eos_doctor.py": b"# legacy v1.10.4 doctor\n",
        "eos_version.py": b'EOS_VERSION = "1.10.4"\n',
        "eos_templates/WORK_CARD.md": b"# legacy template\n",
        "EOS_AGENT_RULES.md": b"# Legacy v1.10.4 Rules\n",
        "EOS_ASSISTANT_KNOWLEDGE.md": b"**EOS Version:** `1.10.4`\n",
        "site_assets/eos-widget.js": b"// legacy widget\n",
    }
    file_hashes: dict[str, str] = {}
    for rel, content in legacy_files.items():
        dest = eos_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        file_hashes[rel] = hashlib.sha256(content).hexdigest()

    (eos_dir / "EOS_MANIFEST.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "eos_version": "1.10.4",
                "upstream_repo": "novaspivack/eos",
                "file_sha256": file_hashes,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # User-owned configs & custom files that MUST survive upgrade & doctor --fix
    (eos_dir / "eos_repo_config.yaml").write_text(
        "schema_version: 1\nrepo_id: custom-v110\npush_policy: no_push\ntool_path: eos/epic.py\n",
        encoding="utf-8",
    )
    (eos_dir / "eos_local_streams.yaml").write_text("streams: []\n", encoding="utf-8")
    (eos_dir / "mandates.yaml").write_text("mandates: []\n", encoding="utf-8")
    (eos_dir / "footers" / "custom.md").write_text("# Custom Footer\n", encoding="utf-8")
    (eos_dir / "custom_user_note.txt").write_text("keep me\n", encoding="utf-8")

    (repo / ".gitignore").write_text("\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "seed v1.10.4 install")
    return repo


# ---------------------------------------------------------------------------
# BUG-001-01: Auto-prune v1.x files on upgrade & doctor --fix + dual manifest
# ---------------------------------------------------------------------------


def test_bug001_01_upgrade_prunes_v1_files_and_passes_strict_verify(tmp_path: Path) -> None:
    install_mod = _load_script("install")
    repo = _seed_v110_repo(tmp_path, "upgrade_prune")
    eos_dir = repo / "eos"

    # Opt-out --no-prune-legacy preserves legacy files on upgrade
    repo_optout = _seed_v110_repo(tmp_path, "upgrade_noprune")
    res_noprune = install_mod.upgrade(repo_optout, prune_legacy=False)
    assert res_noprune["pruned"] == []
    assert (repo_optout / "eos" / "eos_security.py").is_file()
    assert (repo_optout / "eos" / "EOS_MANIFEST.json").is_file()

    # CLI --upgrade prunes legacy v1.x files, prints pruned count, and preserves user configs
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "install.py"),
            "--destination",
            str(repo),
            "--upgrade",
            "--no-ingest",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "legacy pruned" in proc.stdout

    # Obsolete v1.x files are gone
    for obsolete in (
        "eos_security.py",
        "eos_doctor.py",
        "eos_version.py",
        "eos_templates/WORK_CARD.md",
        "eos_templates",
        "EOS_AGENT_RULES.md",
        "EOS_ASSISTANT_KNOWLEDGE.md",
        "site_assets/eos-widget.js",
        "EOS_MANIFEST.json",
    ):
        assert not (eos_dir / obsolete).exists(), f"Should have pruned {obsolete}"

    # User-owned files are strictly preserved
    assert "custom-v110" in (eos_dir / "eos_repo_config.yaml").read_text(encoding="utf-8")
    assert (eos_dir / "eos_local_streams.yaml").read_text(encoding="utf-8") == "streams: []\n"
    assert (eos_dir / "mandates.yaml").read_text(encoding="utf-8") == "mandates: []\n"
    assert (eos_dir / "footers" / "custom.md").read_text(encoding="utf-8") == "# Custom Footer\n"
    assert (eos_dir / "custom_user_note.txt").read_text(encoding="utf-8") == "keep me\n"

    # verify_repo_security passes cleanly with zero critical findings (0 Read-Only lock!)
    sec = cns_trust.verify_repo_security(repo, include_global=False)
    assert sec["ok"] is True, sec["critical_findings"]
    assert sec["critical_findings"] == []


def test_bug001_01_doctor_detects_and_fixes_leftover_v1_files(tmp_path: Path) -> None:
    install_mod = _load_script("install")
    repo = _seed_v110_repo(tmp_path, "doctor_fix_v1")
    eos_dir = repo / "eos"
    # Simulate an older upgrade that left v1.x shipped files behind alongside CNS_MANIFEST.json
    install_mod.upgrade(repo, prune_legacy=False)

    # Also plant an arbitrary custom script outside allowlist — doctor --fix must NEVER delete it
    (eos_dir / "custom_user_helper.py").write_text("# user script\n", encoding="utf-8")

    rep_ro = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    v1_findings = [
        f for f in rep_ro["findings"] if f["code"] == "DOC-04" and f["category"] == "legacy_v1_framework_files"
    ]
    assert len(v1_findings) == 1
    assert v1_findings[0]["severity"] == "error"
    assert v1_findings[0]["auto_fixable"] is True
    assert "doctor --fix" in v1_findings[0]["recommendation"]

    # doctor --fix removes only verified legacy v1.x framework files
    rep_fix = cns_doctor.run_doctor(repo, include_global=False, check_epics=False, fix=True)
    assert any("obsolete v1.x shipped framework file(s)" in fx for fx in rep_fix["applied_fixes"])
    assert not (eos_dir / "eos_security.py").exists()
    assert not (eos_dir / "eos_doctor.py").exists()
    assert not (eos_dir / "EOS_MANIFEST.json").exists()
    assert not (eos_dir / "eos_templates").exists()
    # Preserved configs + arbitrary non-legacy user script remain untouched
    assert (eos_dir / "eos_repo_config.yaml").is_file()
    assert (eos_dir / "mandates.yaml").is_file()
    assert (eos_dir / "footers" / "custom.md").is_file()
    assert (eos_dir / "custom_user_helper.py").is_file()
    # Only the non-legacy custom_user_helper.py triggers security now; remove it and verify strict pass
    (eos_dir / "custom_user_helper.py").unlink()
    sec = cns_trust.verify_repo_security(repo, include_global=False)
    assert sec["ok"] is True, sec["critical_findings"]


def test_bug001_01_install_global_upgrade_syncs_cns_and_legacy_eos_manifests(tmp_path: Path) -> None:
    install_global_mod = _load_script("install_global")
    fake_home = tmp_path / "home"
    cns_prefix = fake_home / ".cns"
    legacy_trusted = fake_home / ".eos" / "trusted"
    legacy_trusted.mkdir(parents=True)
    # Seed stale v1.10.4 file and old manifest in ~/.eos/trusted/
    (legacy_trusted / "eos_security.py").write_text("# stale v1.10.4\n", encoding="utf-8")
    (legacy_trusted / "OFFICIAL_MANIFEST.json").write_text(
        json.dumps({"schema_version": 1, "eos_version": "1.10.4", "file_sha256": {}}),
        encoding="utf-8",
    )

    res = install_global_mod.install_global_cns(
        cns_prefix,
        upgrade=True,
        home_dir=fake_home,
    )
    cns_manifest = json.loads((cns_prefix / "trusted" / "OFFICIAL_MANIFEST.json").read_text(encoding="utf-8"))
    eos_manifest = json.loads((legacy_trusted / "OFFICIAL_MANIFEST.json").read_text(encoding="utf-8"))

    assert res["legacy_manifest_path"] == legacy_trusted / "OFFICIAL_MANIFEST.json"
    assert cns_manifest["cns_version"] == CNS_VERSION
    assert eos_manifest["cns_version"] == CNS_VERSION
    assert eos_manifest["file_sha256"] == cns_manifest["file_sha256"]
    assert not (legacy_trusted / "eos_security.py").exists()


# ---------------------------------------------------------------------------
# BUG-001-02: DOC-15 pricing/reprice & DOC-02 managed rule blocks/prose
# ---------------------------------------------------------------------------


def test_bug001_02_finops_pricing_effort_normalization_and_reprice(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "finops_repro")
    (repo / ".gitignore").write_text("\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")

    # 1. All newly added models + effort variants price as exact without prefix_fallback
    exact_models = (
        "gemini-4-helium",
        "gemini-4-helium-high",
        "gemini-4-helium-thinking",
        "gpt-5.4-mini",
        "gpt-5.4-mini-medium",
        "gpt-5.4-nano",
        "gpt-5.3-codex-spark",
        "gpt-5.3-codex-spark-xhigh",
        "gpt-4o",
        "gpt-4o-mini",
        "o3-mini",
        "claude-3-7-sonnet",
        "claude-3-7-sonnet-thinking",
        "claude-3-5-sonnet",
        "claude-3-5-haiku",
        "codex-auto-review",
        "gpt-6.3",
        "gpt-6.3-astra",
        "claude-opus-4-6-thinking",
    )
    for model_name in exact_models:
        est = cns_finops.estimate_event_cost(
            repo,
            model=model_name,
            input_tokens=100_000,
            output_tokens=10_000,
        )
        assert est["unpriced"] is False, f"{model_name} unpriced: {est}"
        assert est["match_type"] == "exact", f"{model_name} not exact: {est}"
        assert est["cost_source"] == "estimated_fallback", f"{model_name}: {est}"
        assert est["cost_usd"] is not None and est["cost_usd"] > 0.0

    # OpenAI/OpenRouter gpt-6-thinking stays rejected per pricing honesty contract
    rej = cns_finops.estimate_event_cost(repo, model="gpt-6-thinking", input_tokens=10_000, output_tokens=1_000)
    assert rej["unpriced"] is True

    # 2. Historical unpriced ledger & rollup events for newly-priced models do NOT trigger DOC-15
    ledger_p = cns_device.usage_ledger_path(repo)
    ledger_p.parent.mkdir(parents=True, exist_ok=True)
    ledger_p.write_text(
        json.dumps(
            {
                "version": 1,
                "events": [
                    {
                        "kind": "usage",
                        "tool": "codex",
                        "model": "codex-auto-review",
                        "input_tokens": 50_000,
                        "output_tokens": 5_000,
                        "tokens": 55_000,
                        "cost_usd": None,
                        "cost_source": "unattributed",
                        "unpriced": True,
                    },
                    {
                        "kind": "usage",
                        "tool": "codex",
                        "model": "gpt-6.3-astra",
                        "input_tokens": 40_000,
                        "output_tokens": 4_000,
                        "tokens": 44_000,
                        "cost_usd": None,
                        "cost_source": "unattributed",
                        "unpriced": True,
                    },
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    os.chmod(ledger_p, 0o600)
    summary = cns_finops.summarize_unpriced_and_prefix_models(repo)
    assert summary["unpriced_models"] == []
    assert summary["prefix_fallback_models"] == []

    rep_ro = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    assert not any(f["code"] == "DOC-15" and f["category"] == "finops_unpriced_models" for f in rep_ro["findings"])

    # 3. doctor --fix reprices stored historical ledger records cleanly
    rep_fix = cns_doctor.run_doctor(repo, include_global=False, check_epics=False, fix=True)
    assert any("Re-priced 2 ledger event(s)" in fx for fx in rep_fix["applied_fixes"])
    ledger = cns_device.load_usage_ledger(repo)
    for ev in ledger["events"]:
        assert ev["cost_source"] == "estimated_fallback"
        assert ev["cost_usd"] > 0.0


def test_bug001_02_managed_rule_blocks_refresh_and_historical_prose_exempt(tmp_path: Path) -> None:
    install_mod = _load_script("install")
    repo = _seed_v110_repo(tmp_path, "rule_blocks")

    agents_md = repo / "AGENTS.md"
    agents_md.write_text(
        "# Project Custom Header\n\n"
        "Note: This repository was formerly EOS v1.10.4 before upgrading.\n"
        "Also migrated from EOS v0.9.0 earlier.\n\n"
        "<!-- eos:start -->\n"
        "# Stale EOS v0.9.0 Block\n"
        "Read eos/EOS_AGENT_RULES.md.\n"
        "<!-- eos:end -->\n\n"
        "# Project Custom Footer\nKeep this intact.\n",
        encoding="utf-8",
    )
    claude_md = repo / "CLAUDE.md"
    claude_md.write_text(
        "Custom top.\n\n<!-- cns:start -->\nOld EOS v1.2.0 text\n<!-- cns:end -->\n\nCustom bottom.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "AGENTS.md", "CLAUDE.md")
    _git(repo, "commit", "-qm", "add managed rule files")

    # Read-only doctor flags stale block inside markers as auto_fixable, while ignoring historical prose!
    # First upgrade framework only without refreshing rule blocks so we test doctor --fix directly
    install_mod.upgrade(repo, refresh_rule_blocks=False)
    rep_ro = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    doc02 = [f for f in rep_ro["findings"] if f["code"] == "DOC-02"]
    assert len(doc02) == 2
    assert all(f["auto_fixable"] is True for f in doc02)
    assert not any("formerly EOS" in f["details"]["excerpt"] for f in doc02)

    # doctor --fix refreshes managed blocks and clears DOC-02 while preserving custom prose
    rep_fix = cns_doctor.run_doctor(repo, include_global=False, check_epics=False, fix=True)
    assert not any(f["code"] == "DOC-02" for f in rep_fix["findings"])
    new_agents = agents_md.read_text(encoding="utf-8")
    assert "# Project Custom Header" in new_agents
    assert "formerly EOS v1.10.4" in new_agents
    assert "# Project Custom Footer\nKeep this intact." in new_agents
    assert "<!-- cns:start -->" in new_agents and "<!-- eos:start -->" not in new_agents
    assert "EOS v0.9.0 Block" not in new_agents

    # install.py --upgrade also refreshes managed rule blocks automatically
    claude_md.write_text(
        "Custom top.\n\n<!-- eos:start -->\nStale EOS v1.0.0\n<!-- eos:end -->\n\nCustom bottom.\n",
        encoding="utf-8",
    )
    res_up = install_mod.upgrade(repo)
    assert "CLAUDE.md" in res_up["refreshed_rules"]
    new_claude = claude_md.read_text(encoding="utf-8")
    assert "Custom top." in new_claude and "Custom bottom." in new_claude
    assert "<!-- cns:start -->" in new_claude and "Stale EOS v1.0.0" not in new_claude


def test_doc02_doc03_spdx_license_tokens_do_not_false_positive(tmp_path: Path) -> None:
    """v2.2.1: SPDX license tokens (FSL-1.1-Apache-2.0, Apache-2.0, GPL-2.0, etc.) never trigger DOC-02/DOC-03."""
    agents_md = tmp_path / "AGENTS.md"
    agents_md.write_text(
        "SwarmCNS™ (FSL-1.1-Apache-2.0 Core + Apache-2.0 Edge)\n"
        "SwarmCNS supports MPL-2.0, GPL-2.0-or-later, LGPL-2.1, AGPL-3.0, CC-BY-4.0, and CC0-1.0.\n"
        "SwarmCNS v2.2.1\n",
        encoding="utf-8",
    )
    assert cns_doctor._find_stale_eos_version_refs(agents_md, "2.2.1") == []

    # Real stale SwarmCNS/EOS version references on a line that ALSO mentions Apache-2.0 still flag cleanly
    mixed_md = tmp_path / "MIXED.md"
    mixed_md.write_text("SwarmCNS v1.10.1 (Apache-2.0)\n", encoding="utf-8")
    hits = cns_doctor._find_stale_eos_version_refs(mixed_md, "2.2.1")
    assert len(hits) == 1
    assert hits[0][0] == 1
    assert hits[0][1] == "1.10.1"


# ---------------------------------------------------------------------------
# S1-03: Shipped-Card Closeout & GC (cns_gc.py, DOC-21, rules/playbook/skill)
# ---------------------------------------------------------------------------


def _create_epic_with_cards(
    repo: Path,
    epic_id: str,
    *,
    epic_status: str = "active",
    in_deferred: bool = False,
) -> Path:
    ep_dir = (repo / "specs" / "DEFERRED" / epic_id) if in_deferred else (repo / "specs" / epic_id)
    epic_mod.init_epic(ep_dir, epic_id, f"Title {epic_id}", scope="Test scope")
    if epic_status != "active":
        ep_md = ep_dir / "_cns" / "EPIC.md"
        txt = ep_md.read_text(encoding="utf-8").replace("status: active", f"status: {epic_status}", 1)
        ep_md.write_text(txt, encoding="utf-8")
    return ep_dir


def test_s1_03_gc_shipped_drift_zero_false_positives_and_non_destructive_apply(tmp_path: Path, capsys) -> None:
    repo = _init_git_repo(tmp_path, "gc_repo")
    (repo / ".gitignore").write_text("\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")

    # Create shipped git tag v2.0.1 (v2.1.0 is NOT tagged)
    (repo / "README.md").write_text("# GC Test\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-qm", "init")
    _git(repo, "tag", "-a", "v2.0.1", "-m", "v2.0.1")

    # 1. Drift (a): Completed epic (N/N done) still status: active
    ep_done = _create_epic_with_cards(repo, "EPIC_010_DON", epic_status="active")
    ep10 = epic_mod.load_epic(ep_done)
    epic_mod.new_card(ep10, "S1-01", "Already done", "S1", status="done", scope="Done")

    # 2. Drift (b): Release-gate card left in_progress after v2.0.1 shipped
    ep_rel = _create_epic_with_cards(repo, "EPIC_011_REL", epic_status="active")
    ep11 = epic_mod.load_epic(ep_rel)
    epic_mod.new_card(
        ep11,
        "S6-01",
        "Release Gate v2.0.1",
        "S6",
        status="in_progress",
        tags=["release-gate"],
        scope="Release v2.0.1",
    )

    # 3. Drift (c): Linked roadmap/inbox card pointing to completed epic / shipped tag
    ep_done2 = _create_epic_with_cards(repo, "EPIC_012_CMP", epic_status="complete")
    ep12 = epic_mod.load_epic(ep_done2)
    epic_mod.new_card(ep12, "S1-01", "Shipped feature", "S1", status="done", scope="Done")

    ep_ide = _create_epic_with_cards(repo, "EPIC_000_IDE", epic_status="active", in_deferred=True)
    c_link = ep_ide / "_cns" / "work" / "IDE-01.md"
    c_link.write_text(
        "---\n"
        "id: IDE-01\n"
        'title: "Roadmap tracker for EPIC_012_CMP"\n'
        "stage: IDE\n"
        "kind: roadmap\n"
        "status: todo\n"
        "target_epic: EPIC_012_CMP\n"
        'created: "2026-12-10"\n'
        'updated: "2026-12-10"\n'
        "---\n\n# IDE-01\n\n## History\n\n- 2026-12-10 — created\n",
        encoding="utf-8",
    )

    # 4. Non-drift (MUST yield 0 false positives):
    # - Active epic with open work + future v2.1.0 release-gate mentioning v2.0.1
    ep_active = _create_epic_with_cards(repo, "EPIC_013_ACT", epic_status="active")
    ep13 = epic_mod.load_epic(ep_active)
    epic_mod.new_card(
        ep13,
        "S6-02",
        "Release Gate v2.1.0 (after v2.0.1)",
        "S6",
        status="in_progress",
        tags=["release-gate"],
        scope="Release v2.1.0",
    )
    # - Standing DEFERRED ideas card with wake_on (never auto-closed!)
    c_wake = ep_ide / "_cns" / "work" / "IDE-02.md"
    c_wake.write_text(
        "---\n"
        "id: IDE-02\n"
        'title: "Future follow-on after EPIC_012_CMP"\n'
        "stage: IDE\n"
        "status: deferred\n"
        "wake_on:\n"
        "  epic_complete: EPIC_012_CMP\n"
        'created: "2026-12-10"\n'
        'updated: "2026-12-10"\n'
        "---\n\n# IDE-02\n\n## History\n\n- 2026-12-10 — created\n",
        encoding="utf-8",
    )

    # Read-only scan & DOC-21
    scan = cns_gc.scan_shipped_drift(repo)
    assert scan["counts"]["completed_epics_still_active"] == 1
    assert scan["counts"]["release_gate_cards_open"] == 1
    assert scan["counts"]["linked_shipped_cards_open"] == 1
    assert scan["counts"]["total"] == 3

    rep_doc = cns_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    doc21 = [f for f in rep_doc["findings"] if f["code"] == "DOC-21"]
    assert len(doc21) == 3
    assert all(f["severity"] == "warning" and f["auto_fixable"] is True for f in doc21)

    # Dry-run makes zero mutations
    dry = cns_gc.run_shipped_gc(repo, apply=False, epic_mod=epic_mod)
    assert dry["mode"] == "dry_run"
    assert dry["deleted_files"] == []
    assert "status: active" in (ep_done / "_cns" / "EPIC.md").read_text(encoding="utf-8")

    # Apply closes cards + epics + checkpoints without deleting any file
    applied = cns_gc.run_shipped_gc(repo, apply=True, epic_mod=epic_mod)
    assert applied["mode"] == "apply"
    assert applied["deleted_files"] == []
    assert applied["clean"] is True
    assert "status: complete" in (ep_done / "_cns" / "EPIC.md").read_text(encoding="utf-8")
    assert "status: complete" in (ep_rel / "_cns" / "EPIC.md").read_text(encoding="utf-8")
    assert "status: done" in (ep_rel / "_cns" / "work" / "S6-01.md").read_text(encoding="utf-8")
    assert "status: done" in c_link.read_text(encoding="utf-8")
    # Non-drift items untouched
    assert "status: in_progress" in (ep_active / "_cns" / "work" / "S6-02.md").read_text(encoding="utf-8")
    assert "status: deferred" in c_wake.read_text(encoding="utf-8")
    assert c_link.exists() and (ep_rel / "_cns" / "work" / "S6-01.md").exists()

    # cmd_gc CLI handler works cleanly
    rc = cns_gc.cmd_gc(
        argparse.Namespace(repo=repo, shipped=True, dry_run=True, apply=False, exclude_private=False, strict=True, as_json=True),
        epic_mod=epic_mod,
    )
    assert rc == 0
    out_json = json.loads(capsys.readouterr().out)
    assert out_json["clean"] is True


def test_s1_03_rules_playbook_and_cns_ship_enforce_gc_closeout() -> None:
    rules_txt = (ROOT / "instructions" / "CNS_AGENT_RULES.md").read_text(encoding="utf-8")
    playbook_txt = (ROOT / "docs" / "RELEASE_PLAYBOOK.md").read_text(encoding="utf-8")
    assert "gc --shipped" in rules_txt and "DOC-21" in rules_txt
    assert "gc --shipped --dry-run --strict" in playbook_txt
    assert "gc --shipped --apply" in playbook_txt
    for rel_skill in (
        "plugins/agent-plugin/skills/cns-ship/SKILL.md",
        "plugins/antigravity-swarmcns/skills/cns-ship/SKILL.md",
        "plugins/claude-swarmcns/commands/cns-ship.md",
    ):
        txt = (ROOT / rel_skill).read_text(encoding="utf-8")
        assert "gc --shipped" in txt


def test_tracked_only_require_hashes_ignores_gitignored_non_receipt_evidence(tmp_path: Path) -> None:
    """Gitignored non-receipt evidence (e.g. internal/screenshots/*) must not fail stale --tracked-only --require-hashes on fresh CI clones, while missing tracked evidence and missing verify receipts still fail closed."""
    import hashlib
    import streams as streams_mod

    repo = _init_git_repo(tmp_path / "ci_clone")
    (repo / ".gitignore").write_text("internal/screenshots/\n.cns-local/\n", encoding="utf-8")
    ep = repo / "specs" / "EPIC_018_SIM"
    epic_mod.init_epic(ep, "EPIC_018_SIM", "Visual QA", False, "Visual QA scope")
    ev_dir = ep / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    receipt = ev_dir / "verify-S18-06.log"
    receipt.write_text(
        "EOS Verification Receipt (v2.1.0)\n"
        "Card: S18-06\n"
        "Epic: EPIC_018_SIM\n"
        "Agent: worker-1\n"
        "Command: pytest -q\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Duration (s): 1.2\n"
        "Receipt Schema: v2\n"
        "Owned Files SHA-256: sha256:empty\n",
        encoding="utf-8",
    )
    r_sha = hashlib.sha256(receipt.read_bytes()).hexdigest()

    # Card 1: valid hashed receipt + gitignored screenshot missing on fresh CI runner -> MUST PASS
    card_ok = ep / "_cns" / "work" / "S18-06.md"
    card_ok.write_text(
        "---\n"
        "id: S18-06\n"
        'title: "Visual QA"\n'
        "stage: S1\n"
        "status: done\n"
        "depends_on: []\n"
        "decisions: []\n"
        "spec: []\n"
        'evidence: ["evidence/verify-S18-06.log", "internal/screenshots/demo.png"]\n'
        "evidence_hashes:\n"
        f'  "evidence/verify-S18-06.log": "sha256:{r_sha}"\n'
        'created: "2026-12-13"\n'
        'updated: "2026-12-13"\n'
        "---\n\n# S18-06\n\n## Scope\n\nx\n\n## Acceptance\n\nx\n\n## Key facts\n\nx\n\n## History\n\n- done\n\n## Remaining\n\nnone\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo), "add", ".gitignore", "specs"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "seed"], check=True, capture_output=True)

    stale_ok = streams_mod.scan_repo_stale_evidence(
        repo, epic_mod=epic_mod, tracked_only=True, require_hashes=True
    )
    assert stale_ok == []

    # Card 2: missing non-gitignored tracked doc -> MUST STILL FAIL
    card_bad_doc = ep / "_cns" / "work" / "S18-07.md"
    card_bad_doc.write_text(
        "---\n"
        "id: S18-07\n"
        'title: "Missing tracked doc"\n'
        "stage: S1\n"
        "status: done\n"
        "depends_on: []\n"
        "decisions: []\n"
        "spec: []\n"
        'evidence: ["evidence/verify-S18-06.log", "docs/not_committed.md"]\n'
        "evidence_hashes:\n"
        f'  "evidence/verify-S18-06.log": "sha256:{r_sha}"\n'
        'created: "2026-12-13"\n'
        'updated: "2026-12-13"\n'
        "---\n\n# S18-07\n\n## Scope\n\nx\n\n## Acceptance\n\nx\n\n## Key facts\n\nx\n\n## History\n\n- done\n\n## Remaining\n\nnone\n",
        encoding="utf-8",
    )
    stale_bad = streams_mod.scan_repo_stale_evidence(
        repo, epic_mod=epic_mod, tracked_only=True, require_hashes=True
    )
    assert any(item["uid"] == "EPIC_018_SIM/S18-07" for item in stale_bad)
    assert not any(item["uid"] == "EPIC_018_SIM/S18-06" for item in stale_bad)

    # Card 3: missing verify receipt even if under gitignored path -> MUST STILL FAIL
    card_bad_rec = ep / "_cns" / "work" / "S18-08.md"
    card_bad_rec.write_text(
        "---\n"
        "id: S18-08\n"
        'title: "Missing gitignored receipt"\n'
        "stage: S1\n"
        "status: done\n"
        "depends_on: []\n"
        "decisions: []\n"
        "spec: []\n"
        'evidence: ["internal/screenshots/verify-S18-08.log"]\n'
        'created: "2026-12-13"\n'
        'updated: "2026-12-13"\n'
        "---\n\n# S18-08\n\n## Scope\n\nx\n\n## Acceptance\n\nx\n\n## Key facts\n\nx\n\n## History\n\n- done\n\n## Remaining\n\nnone\n",
        encoding="utf-8",
    )
    stale_rec = streams_mod.scan_repo_stale_evidence(
        repo, epic_mod=epic_mod, tracked_only=True, require_hashes=True
    )
    assert any(item["uid"] == "EPIC_018_SIM/S18-08" for item in stale_rec)
