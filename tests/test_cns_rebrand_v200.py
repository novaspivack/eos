"""Regression tests for SwarmCNS v2.0.0 rebrand, Fair Source/Apache-2.0 split,
dual-read legacy compatibility, migration CLI commands, and brand-token ratchet.

Note: Several tests assert artifacts delivered by card S2-01 (core-runtime):
  - Root LICENSE (FSL-1.1-ALv2), LICENSE-APACHE, and edge Apache-2.0 LICENSE files
  - pyproject.toml / version 2.0.0 / server.json updates
  - actions/eos-proof-check/action.yml and .github/workflows/eos-pr-proof-reusable.yml shims
  - +eos-inbox dual-read fallback in cns_intake.py
  - `cns migrate` and `cns service migrate-launchd` subcommands
  - Brand-token ratchet in scripts/check_cns_invariants.py
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import epic  # noqa: E402
import cns_config  # noqa: E402
import cns_intake  # noqa: E402
import cns_trust  # noqa: E402
import cns_version  # noqa: E402


def _parse_pyproject_scripts(pyproject_text: str) -> tuple[dict[str, str], dict[str, str]]:
    """Minimal TOML parser for [project] and [project.scripts] compatible with Python 3.10+."""
    try:
        import tomllib  # type: ignore[import-not-found]

        data = tomllib.loads(pyproject_text)
        proj = data.get("project") or {}
        scripts = proj.get("scripts") or {}
        return {k: str(v) for k, v in proj.items() if isinstance(v, (str, int, float, bool))}, {
            str(k): str(v) for k, v in scripts.items()
        }
    except ModuleNotFoundError:
        pass

    sections: dict[str, dict[str, str]] = {}
    cur = ""
    for raw_line in pyproject_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = line[1:-1].strip()
            sections.setdefault(cur, {})
            continue
        if "=" in line and cur:
            k, v = line.split("=", 1)
            k = k.strip().strip('"').strip("'")
            v = v.strip()
            if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                v = v[1:-1]
            sections[cur][k] = v
    return sections.get("project", {}), sections.get("project.scripts", {})


def _load_invariants_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "check_cns_invariants", SCRIPTS / "check_cns_invariants.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# (a) Fair Source Core + Apache-2.0 Edge License Split
# ---------------------------------------------------------------------------


def test_v200_fair_source_and_apache_license_files() -> None:
    root_license = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "FSL-1.1-ALv2" in root_license
    assert "Copyright (c) 2026 Nova Spivack" in root_license
    assert "support@swarmcns.ai" in root_license
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" not in root_license

    root_apache = ROOT / "LICENSE-APACHE"
    assert root_apache.is_file(), "Missing root LICENSE-APACHE"
    apache_txt = root_apache.read_text(encoding="utf-8")
    assert "Apache License" in apache_txt and "Version 2.0" in apache_txt
    assert "Copyright 2026 Nova Spivack" in apache_txt
    assert 'brackets "[]"' in apache_txt
    assert "Yagiz Nizipli" not in apache_txt

    for rel in (
        "actions/cns-proof-check/LICENSE",
        "actions/eos-proof-check/LICENSE",
        "plugins/LICENSE",
        "examples/ci/LICENSE",
    ):
        edge_lic = ROOT / rel
        assert edge_lic.is_file(), f"Missing Apache-2.0 edge LICENSE at {rel}"
        txt = edge_lic.read_text(encoding="utf-8")
        assert "Apache License" in txt and "Version 2.0" in txt
        assert txt == apache_txt

    antigravity_manifest = json.loads((ROOT / "plugins" / "antigravity-swarmcns" / "plugin.json").read_text(encoding="utf-8"))
    assert antigravity_manifest.get("license") == "Apache-2.0"


# ---------------------------------------------------------------------------
# (b) pyproject.toml, Version 2.0.0, Scripts, and server.json
# ---------------------------------------------------------------------------


def test_v200_pyproject_version_scripts_and_server_json() -> None:
    pyproject_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    project_meta, scripts = _parse_pyproject_scripts(pyproject_text)

    assert project_meta.get("name") == "swarmcns"
    assert project_meta.get("version") == cns_version.CNS_VERSION
    assert project_meta.get("license") == "FSL-1.1-ALv2"
    assert "LICENSE-APACHE" in pyproject_text

    assert scripts.get("cns") == "swarmcns_pkg:main"
    assert scripts.get("scns") == "swarmcns_pkg:main"
    assert scripts.get("swarmcns") == "swarmcns_pkg:main"
    assert scripts.get("cns-mcp") == "swarmcns_pkg:main_mcp"
    assert scripts.get("scns-mcp") == "swarmcns_pkg:main_mcp"
    assert scripts.get("swarmcns-mcp") == "swarmcns_pkg:main_mcp"
    assert scripts.get("eos") == "swarmcns_pkg:main_legacy_eos"
    assert scripts.get("eos-mcp") == "swarmcns_pkg:main_legacy_eos_mcp"
    assert "mg" not in scripts, "Short alias 'mg' must NEVER be registered"

    assert cns_version.CNS_VERSION.startswith("2.")
    assert getattr(cns_version, "EOS_VERSION", None) == cns_version.CNS_VERSION

    import swarmcns_pkg  # noqa: PLC0415

    assert swarmcns_pkg.__version__ == cns_version.CNS_VERSION

    srv = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    assert srv["name"] == "ai.swarmcns/swarmcns"
    assert srv["version"] == cns_version.CNS_VERSION
    assert srv["websiteUrl"] == "https://swarmcns.ai"
    assert srv["repository"]["url"] == "https://github.com/swarmcns/swarmcns"
    assert srv["packages"][0]["identifier"] == "swarmcns"
    assert srv["packages"][0]["version"] == cns_version.CNS_VERSION

    cns_action = (ROOT / "actions" / "cns-proof-check" / "action.yml").read_text(encoding="utf-8")
    assert 'pkg_spec = f"swarmcns=={cns_ver}" if cns_ver else "swarmcns"' in cns_action
    assert 'else "cns"' not in cns_action

    pub_pypi = (ROOT / ".github" / "workflows" / "publish-pypi.yml").read_text(encoding="utf-8")
    assert "https://pypi.org/p/swarmcns" in pub_pypi
    assert "https://pypi.org/p/cns\n" not in pub_pypi


# ---------------------------------------------------------------------------
# (c) Thin Forwarding Shims for Legacy Action & Reusable Workflow
# ---------------------------------------------------------------------------


def test_v200_legacy_ci_forwarding_shims_exist_and_delegate() -> None:
    action_shim = ROOT / "actions" / "eos-proof-check" / "action.yml"
    wf_shim = ROOT / ".github" / "workflows" / "eos-pr-proof-reusable.yml"
    assert action_shim.is_file(), "Missing forwarding shim actions/eos-proof-check/action.yml"
    assert wf_shim.is_file(), "Missing forwarding shim .github/workflows/eos-pr-proof-reusable.yml"

    action_raw = action_shim.read_text(encoding="utf-8")
    action_doc = yaml.safe_load(action_raw)
    assert isinstance(action_doc, dict)
    assert "cns-proof-check" in action_raw
    assert "deprecat" in action_raw.lower()

    wf_raw = wf_shim.read_text(encoding="utf-8")
    wf_doc = yaml.safe_load(wf_raw)
    assert isinstance(wf_doc, dict)
    assert "pull_request_target" not in wf_raw
    assert "cns-pr-proof-reusable.yml" in wf_raw
    assert "deprecat" in wf_raw.lower()


# ---------------------------------------------------------------------------
# (d) Legacy Dual-Read Compatibility (_eos/, eos_repo_config.yaml, EOS_*, +eos-inbox)
# ---------------------------------------------------------------------------


def test_v200_legacy_dual_read_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "legacy_dual_read_repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)

    # 1. Legacy eos_repo_config.yaml
    (repo / "eos").mkdir()
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "schema_version: 1\nrepo_id: legacy-eos-repo\npush_policy: no_push\n",
        encoding="utf-8",
    )
    loaded_cfg = cns_config.load_repo_config(repo_root=repo)
    assert loaded_cfg.get("repo_id") == "legacy-eos-repo"

    # 2. Legacy _eos/ epic layout (scaffold via init_epic then move _cns -> _eos)
    ep_dir = repo / "specs" / "EPIC_001_LEG"
    epic.init_epic(
        ep_dir,
        epic_id="EPIC_001_LEG",
        title="Legacy Epic",
        scope="Verify legacy _eos dual-read.",
        light=True,
    )
    if (ep_dir / "_cns").is_dir() and not (ep_dir / "_eos").exists():
        (ep_dir / "_cns").rename(ep_dir / "_eos")
    assert (ep_dir / "_eos" / "EPIC.md").is_file()
    (ep_dir / "_eos" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: Legacy dual-read card\n"
        "stage: S1\n"
        "lane: core\n"
        "gate: null\n"
        "status: todo\n"
        "agent: null\n"
        "owner: null\n"
        "depends_on: []\n"
        "decisions: []\n"
        "spec: []\n"
        "evidence: []\n"
        "created: 2026-12-01\n"
        "updated: 2026-12-01\n"
        "---\n\n"
        "## Scope\nVerify legacy _eos dual-read.\n\n"
        "## Acceptance\n- [ ] Passes\n\n"
        "## Key facts\n\n"
        "## Remaining\n- None.\n\n"
        "## History\n- 2026-12-01 00:00 ET — Created.\n",
        encoding="utf-8",
    )
    ep = epic.load_epic(ep_dir)
    cards, errs = epic.load_cards(ep)
    assert errs == []
    assert "S1-01" in cards
    epic.main(["render", "--epic", str(ep_dir)])
    ep = epic.load_epic(ep_dir)
    rep = epic.validate(ep, strict=True)
    assert rep.errors == []

    # 3. Legacy EOS_* env var fallback when CNS_* is unset
    legacy_home = tmp_path / "legacy_eos_global_home"
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(legacy_home))
    assert cns_trust.global_eos_home().resolve() == legacy_home.resolve()

    # 4. Legacy +eos-inbox alongside canonical +cns-inbox
    mg_primary = cns_intake.parse_recipient_alias("ops+cns-inbox@example.com")
    eos_primary = cns_intake.parse_recipient_alias("ops+eos-inbox@example.com")
    assert mg_primary is not None and mg_primary["is_primary"] is True
    assert eos_primary is not None and eos_primary["is_primary"] is True
    eos_repo = cns_intake.parse_recipient_alias("ops+eos-inbox-alpha@example.com")
    assert eos_repo is not None and eos_repo["repo_slug"] == "alpha"


# ---------------------------------------------------------------------------
# (e) `cns migrate` & `cns service migrate-launchd`
# ---------------------------------------------------------------------------


def test_v200_cns_migrate_dry_run_apply_and_idempotency(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "migrate_repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)

    (repo / "eos").mkdir()
    (repo / "eos" / "eos_repo_config.yaml").write_text("schema_version: 1\nrepo_id: mig\n", encoding="utf-8")
    (repo / "specs").mkdir()
    (repo / "specs" / "EOS_HOME.md").write_text("# EOS Home\n", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_MIG"
    (ep_dir / "_eos" / "work").mkdir(parents=True)
    (ep_dir / "_eos" / "EPIC.md").write_text("---\nid: EPIC_001_MIG\nstatus: active\n---\n", encoding="utf-8")
    (ep_dir / "_eos" / "STATE.md").write_text("# State\n", encoding="utf-8")
    (ep_dir / "_eos" / "DECISIONS.md").write_text("# Decisions\n", encoding="utf-8")
    (ep_dir / "_eos" / "work" / "S1-01.md").write_text("---\nid: S1-01\nstatus: todo\n---\n", encoding="utf-8")
    (repo / ".eos-board").mkdir()
    (repo / ".eos-board" / "messages.jsonl").write_text('{"id":"m1"}\n', encoding="utf-8")
    (repo / ".eos-local").mkdir()
    (repo / ".eos-local" / "policy.json").write_text("{}\n", encoding="utf-8")

    # 1. --dry-run leaves repo untouched
    capsys.readouterr()
    rc_dry = epic.main(["migrate", "--repo", str(repo), "--dry-run", "--json"])
    assert rc_dry == 0
    dry_out = json.loads(capsys.readouterr().out)
    assert dry_out.get("dry_run") is True
    assert (ep_dir / "_eos" / "work" / "S1-01.md").is_file()
    assert not (ep_dir / "_cns").exists()

    # 2. --apply migrates cleanly preserving data
    capsys.readouterr()
    rc_apply = epic.main(["migrate", "--repo", str(repo), "--apply", "--json"])
    assert rc_apply == 0
    apply_out = json.loads(capsys.readouterr().out)
    assert apply_out.get("ok") is True
    assert (ep_dir / "_cns" / "work" / "S1-01.md").is_file()
    assert (repo / "specs" / "CNS_HOME.md").is_file()
    assert (repo / ".cns-board" / "messages.jsonl").read_text(encoding="utf-8") == '{"id":"m1"}\n'
    assert (repo / ".cns-local" / "policy.json").read_text(encoding="utf-8") == "{}\n"
    assert (
        (repo / "cns_repo_config.yaml").is_file()
        or (repo / "eos" / "cns_repo_config.yaml").is_file()
        or (repo / "cns" / "cns_repo_config.yaml").is_file()
    )

    # 3. Second --apply is idempotent
    capsys.readouterr()
    rc_idem = epic.main(["migrate", "--repo", str(repo), "--apply", "--json"])
    assert rc_idem == 0
    idem_out = json.loads(capsys.readouterr().out)
    assert idem_out.get("ok") is True


def test_v200_service_migrate_launchd_dry_run_apply_and_idempotency(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    la_dir = tmp_path / "LaunchAgents"
    la_dir.mkdir()
    legacy_plist = la_dir / "dev.epicos.watcher.plist"
    legacy_plist.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0"><dict>\n'
        '  <key>Label</key><string>dev.epicos.watcher</string>\n'
        '  <key>ProgramArguments</key><array><string>/usr/bin/true</string></array>\n'
        '</dict></plist>\n',
        encoding="utf-8",
    )

    # 1. --dry-run previews without removing dev.epicos.* or writing ai.swarmcns.*
    capsys.readouterr()
    rc_dry = epic.main(
        ["service", "migrate-launchd", "--launch-agents-dir", str(la_dir), "--dry-run", "--json"]
    )
    assert rc_dry == 0
    dry_out = json.loads(capsys.readouterr().out)
    assert dry_out.get("dry_run") is True
    assert legacy_plist.is_file()
    assert not list(la_dir.glob("ai.swarmcns.*.plist"))

    # 2. --apply unloads/migrates dev.epicos.* -> ai.swarmcns.*
    capsys.readouterr()
    rc_apply = epic.main(
        ["service", "migrate-launchd", "--launch-agents-dir", str(la_dir), "--apply", "--json"]
    )
    assert rc_apply == 0
    apply_out = json.loads(capsys.readouterr().out)
    assert apply_out.get("ok") is True
    migrated_plists = list(la_dir.glob("ai.swarmcns.*.plist"))
    assert migrated_plists, "Expected ai.swarmcns.*.plist to be written"
    assert not legacy_plist.exists(), "Legacy dev.epicos.watcher.plist should be retired after migration"

    # 3. Second --apply is idempotent
    capsys.readouterr()
    rc_idem = epic.main(
        ["service", "migrate-launchd", "--launch-agents-dir", str(la_dir), "--apply", "--json"]
    )
    assert rc_idem == 0
    idem_out = json.loads(capsys.readouterr().out)
    assert idem_out.get("ok") is True


# ---------------------------------------------------------------------------
# (f) Brand-Token Ratchet in scripts/check_cns_invariants.py
# ---------------------------------------------------------------------------


def _find_brand_ratchet_fn(mod: Any) -> Any:
    for attr in dir(mod):
        if attr.startswith("check_") and "brand" in attr.lower():
            fn = getattr(mod, attr)
            if callable(fn):
                return fn
    raise AssertionError("Brand-token ratchet check_* function missing in scripts/check_cns_invariants.py")


def test_v200_brand_token_ratchet_catches_leaks_and_allows_history_and_third_party(tmp_path: Path) -> None:
    inv_mod = _load_invariants_module()
    brand_fn = _find_brand_ratchet_fn(inv_mod)

    # 1. Live repository must pass cleanly
    live_errs: list[str] = []
    brand_fn(live_errs, repo_root=ROOT)
    assert live_errs == [], f"Live repo brand-token ratchet failed: {live_errs}"

    # 2. Negative: injected legacy tokens on a public surface MUST fail
    bad_root = tmp_path / "bad_brand_repo"
    bad_root.mkdir()
    (bad_root / "README.md").write_text(
        "# Welcome\nVisit https://epicos.dev or github.com/novaspivack/eos (Epic Operating System, AGPL-3.0-only).\n",
        encoding="utf-8",
    )
    bad_errs: list[str] = []
    brand_fn(bad_errs, repo_root=bad_root, tracked_files=["README.md"])
    assert bad_errs, "Brand-token ratchet must reject injected legacy tokens on public README.md"

    # 3. Positive: historical specs/EPIC_001..037, CHANGELOG <= v1.10.x, and third-party marks pass cleanly
    ok_root = tmp_path / "ok_brand_repo"
    (ok_root / "specs" / "EPIC_001_EOS").mkdir(parents=True)
    (ok_root / "specs" / "EPIC_001_EOS" / "EPIC.md").write_text(
        "Historical Epic Operating System novaspivack/eos AGPL-3.0-only.\n",
        encoding="utf-8",
    )
    (ok_root / "CHANGELOG.md").write_text(
        "## 2.0.0 — 2026-12-12\nSwarmCNS Fair Source.\n\n"
        "## 1.10.4 — 2026-12-11\nHistorical EOS (`novaspivack/eos`, `AGPL-3.0-only`).\n",
        encoding="utf-8",
    )
    (ok_root / "README.md").write_text(
        "# SwarmCNS\nNot affiliated with EOS Worldwide, Entrepreneurial Operating System, Epic Online Services, or Arista EOS.\n"
        "Historical releases `<= v1.10.x` (`novaspivack/eos`) remain `AGPL-3.0-only`.\n",
        encoding="utf-8",
    )
    ok_errs: list[str] = []
    brand_fn(
        ok_errs,
        repo_root=ok_root,
        tracked_files=["specs/EPIC_001_EOS/EPIC.md", "CHANGELOG.md", "README.md"],
    )
    assert ok_errs == [], f"Allowlisted historical/third-party references should pass: {ok_errs}"


# ---------------------------------------------------------------------------
# (g) Cold Verifier P0/P1/P2 Regression Tests
# ---------------------------------------------------------------------------


def test_v200_upgrade_simulated_v1104_consumer_repo_preserves_config(tmp_path: Path) -> None:
    import hashlib
    import install as installer  # noqa: PLC0415

    repo = tmp_path / "v1104_consumer"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "tester@example.com"], check=True)

    eos_dir = repo / "eos"
    eos_dir.mkdir()
    epic_bytes = b"#!/usr/bin/env python3\n# legacy v1.10.4 epic.py\n"
    (eos_dir / "epic.py").write_bytes(epic_bytes)
    legacy_cfg = "schema_version: 1\nrepo_id: consumer-v1104\npush_policy: no_push\ntool_path: eos/epic.py\n"
    (eos_dir / "eos_repo_config.yaml").write_text(legacy_cfg, encoding="utf-8")
    legacy_streams = "streams:\n  - id: local_priv\n    path: .eos-local/priv\n"
    (eos_dir / "eos_local_streams.yaml").write_text(legacy_streams, encoding="utf-8")
    (eos_dir / "EOS_MANIFEST.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "eos_version": "1.10.4",
                "upstream_repo": "novaspivack/eos",
                "file_sha256": {
                    "epic.py": hashlib.sha256(epic_bytes).hexdigest(),
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "seed v1.10.4"], check=True)

    res = installer.upgrade(repo)
    assert res["from_version"] == "1.10.4"
    assert res["to_version"] == cns_version.CNS_VERSION
    assert (eos_dir / "CNS_MANIFEST.json").is_file()
    assert (eos_dir / "eos_repo_config.yaml").read_text(encoding="utf-8") == legacy_cfg
    assert (eos_dir / "eos_local_streams.yaml").read_text(encoding="utf-8") == legacy_streams
    assert not (eos_dir / "cns_repo_config.yaml").exists(), "Must not hijack existing eos_repo_config.yaml"
    assert not (eos_dir / "cns_local_streams.yaml").exists(), "Must not hijack existing eos_local_streams.yaml"
    assert "eos_repo_config.yaml" in res["preserved"]
    assert "eos_local_streams.yaml" in res["preserved"]


def test_v200_cns_trust_verifies_migrated_cns_dir_and_legacy_eos_manifest(tmp_path: Path) -> None:
    import hashlib

    repo = tmp_path / "migrated_trust_repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)

    mg_dir = repo / "cns"
    mg_dir.mkdir()
    file_hashes: dict[str, str] = {}
    for rel in cns_trust.CORE_REQUIRED_EOS_FILES:
        payload = f"# stub {rel}\n".encode("utf-8")
        p = mg_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(payload)
        file_hashes[rel] = hashlib.sha256(payload).hexdigest()

    (mg_dir / "EOS_MANIFEST.json").write_text(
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

    global_home = tmp_path / "global_home"
    mg_trusted = global_home / ".cns" / "trusted" / "OFFICIAL_MANIFEST.json"
    mg_trusted.parent.mkdir(parents=True)
    mg_trusted.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "cns_version": "1.10.4",
                "file_sha256": file_hashes,
            }
        ),
        encoding="utf-8",
    )

    critical: list[str] = []
    warnings: list[str] = []
    ok, ver = cns_trust._verify_eos_manifest_and_files(
        repo,
        trusted_manifest_path=None,
        include_global=True,
        global_home=global_home,
        check_signature=False,
        critical=critical,
        warnings=warnings,
    )
    assert ok is True, f"critical={critical}, warnings={warnings}"
    assert ver == "1.10.4"
    assert critical == []


def test_v200_cns_clients_dual_read_legacy_markers_migrate_and_remove() -> None:
    import cns_clients  # noqa: PLC0415

    legacy_doc = "# User Rules\n\n<!-- eos:start -->\nOld EOS Rules\n<!-- eos:end -->\n\n# Footer\n"
    assert cns_clients.inspect_marker_state(legacy_doc) == "valid"

    migrated = cns_clients.apply_marker_rule(legacy_doc, "New SwarmCNS Rules")
    assert migrated == "# User Rules\n\n<!-- cns:start -->\nNew SwarmCNS Rules\n<!-- cns:end -->\n\n# Footer\n"
    assert "<!-- eos:start -->" not in migrated
    assert "<!-- eos:end -->" not in migrated
    assert migrated.count("<!-- cns:start -->") == 1

    removed = cns_clients.remove_marker_rule(legacy_doc)
    assert removed == "# User Rules\n\n# Footer\n"

    mixed_malformed = "<!-- eos:start -->\n<!-- cns:start -->\n<!-- cns:end -->\n<!-- eos:end -->\n"
    assert cns_clients.inspect_marker_state(mixed_malformed) == "malformed"


def test_v200_migrate_dry_run_previews_lock_files_and_tool_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "migrate_dry_run_preview"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)

    (repo / "eos").mkdir()
    (repo / "eos" / "epic.py").write_text("# epic\n", encoding="utf-8")
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "schema_version: 1\nrepo_id: dry\ntool_path: eos/epic.py\n",
        encoding="utf-8",
    )
    (repo / "_eos" / "work").mkdir(parents=True)
    (repo / "_eos" / ".eos.lock").write_text("{}", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_DRY"
    (ep_dir / "_eos" / "work").mkdir(parents=True)
    (ep_dir / "_eos" / ".eos.lock").write_text("{}", encoding="utf-8")

    capsys.readouterr()
    rc = epic.main(["migrate", "--repo", str(repo), "--dry-run", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] is True
    actions = out["actions"]

    assert any(
        a["kind"] == "config_tool_path"
        and a["source"] == "eos/eos_repo_config.yaml"
        and a["status"] == "planned"
        for a in actions
    ), actions
    assert any(
        a["kind"] == "lock_file"
        and a["source"] == "_eos/.eos.lock"
        and a["target"] == "_cns/.cns.lock"
        and a["status"] == "planned"
        for a in actions
    ), actions
    assert any(
        a["kind"] == "lock_file"
        and a["source"] == "specs/EPIC_001_DRY/_eos/.eos.lock"
        and a["target"] == "specs/EPIC_001_DRY/_cns/.cns.lock"
        and a["status"] == "planned"
        for a in actions
    ), actions
    assert (repo / "eos" / "eos_repo_config.yaml").is_file()
    assert (ep_dir / "_eos" / ".eos.lock").is_file()


def test_v200_ci_workflows_and_runtime_edge_defaults() -> None:
    import cns_email_cos  # noqa: PLC0415
    import cns_privacy  # noqa: PLC0415

    # 1. Self-dogfooding cns-pr-proof.yml uses local ./actions/cns-proof-check (no @v2 parse-time chicken-and-egg)
    pr_proof_wf = (ROOT / ".github" / "workflows" / "cns-pr-proof.yml").read_text(encoding="utf-8")
    pr_proof_doc = yaml.safe_load(pr_proof_wf)
    steps = pr_proof_doc["jobs"]["cns-proof"]["steps"]
    assert any(st.get("uses") == "./actions/cns-proof-check" for st in steps)
    assert "cns-pr-proof-reusable.yml@v2" not in pr_proof_wf

    # 2. publish-mcp.yml handles ai.swarmcns/* DNS auth and fails closed without MCP_DNS_PRIVATE_KEY
    pub_mcp_wf = (ROOT / ".github" / "workflows" / "publish-mcp.yml").read_text(encoding="utf-8")
    assert "io.github." in pub_mcp_wf
    assert "MCP_DNS_PRIVATE_KEY" in pub_mcp_wf
    assert "./mcp-publisher login dns" in pub_mcp_wf
    assert "v=MCPv1; k=ed25519; p=" in pub_mcp_wf

    # 3. release.yml matches legacy <!-- eos-latest-release:start/end --> and restores EOS_DISCUSSION_PAT fallback
    rel_wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "secrets.CNS_DISCUSSION_PAT || secrets.EOS_DISCUSSION_PAT || github.token" in rel_wf
    assert "<!-- eos-latest-release:start -->" in rel_wf
    assert "<!-- eos-latest-release:end -->" in rel_wf

    rel_doc = yaml.safe_load(rel_wf)
    publish_step = next(
        st for st in rel_doc["jobs"]["release"]["steps"] if "Publish GitHub Release" in str(st.get("name") or "")
    )
    ns: dict[str, Any] = {}
    m = re.search(r"python3?\s+- <<'PY'\n(.*?)\n\s*PY\b", str(publish_step["run"]), re.DOTALL)
    assert m
    raw_lines = m.group(1).splitlines()
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in raw_lines if ln.strip())
    src = "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"
    exec(compile(src, "release.yml", "exec"), ns)  # noqa: S102
    refreshed = ns["refresh_discussion_body"](
        "Intro\n\n<!-- eos-latest-release:start -->\nold\n<!-- eos-latest-release:end -->\n\nFooter",
        "v2.0.0",
        "swarmcns/swarmcns",
    )
    assert refreshed.count("<!-- cns-latest-release:start -->") == 1
    assert "<!-- eos-latest-release:start -->" not in refreshed
    assert "Intro" in refreshed and "Footer" in refreshed

    # 4. Runtime tunnel default & PRIV-05 skip prefixes
    plist_xml = cns_email_cos.render_launchd_plist(ROOT, "tunnel")
    assert "<string>swarmcns-tunnel</string>" in plist_xml
    assert "epicos-tunnel" not in plist_xml
    assert "cns/templates/" in cns_privacy._PRIV05_SKIP_PREFIXES
    assert "cns/cns_templates/" in cns_privacy._PRIV05_SKIP_PREFIXES


def test_v200_conveniences_and_official_logo_kit(tmp_path: Path) -> None:
    import install_global  # noqa: PLC0415

    # 1. +scns-inbox email alias works alongside +cns-inbox and +eos-inbox
    scns_alias = cns_intake.parse_recipient_alias("owner+scns-inbox-myrepo@example.com")
    assert scns_alias is not None
    assert scns_alias["repo_slug"] == "myrepo"
    worker_js = (ROOT / "examples" / "integrations" / "cloudflare-email-to-cns-inbox" / "worker.js").read_text(encoding="utf-8")
    assert "(?:cns|scns|eos)-inbox" in worker_js

    # 2. `cns ui` shortcut parses cleanly with Dashboard flags
    parser = epic.build_parser()
    ui_args = parser.parse_args(["ui", "--port", "8799", "--no-open", "--read-only"])
    assert ui_args.cmd == "ui"
    assert ui_args.port == 8799
    assert ui_args.no_open is True
    assert ui_args.read_only is True

    # 3. install_global installs cns, scns, swarmcns, and deprecated eos launchers
    g_out = install_global.install_global_cns(prefix=tmp_path / "global_cns")
    for key in ("launcher_path", "scns_launcher_path", "swarmcns_launcher_path", "legacy_launcher_path"):
        assert g_out[key].is_file(), f"Missing global launcher {key}"

    # 4. Official SwarmCNS™ logo kit assets and Dashboard brand lockup
    for rel in (
        "docs/images/swarmcns-cover.png",
        "docs/images/swarmcns-social-preview.png",
        "docs/images/brand/swarmcns-wordmark-color.svg",
        "docs/images/brand/swarmcns-wordmark-reversed.svg",
        "docs/images/brand/swarmcns-favicon-cns.svg",
        "docs/images/brand/swarmcns-favicon-splat.svg",
        "docs/images/brand/favicon.ico",
        "plugins/antigravity-swarmcns/assets/logo.svg",
        "plugins/claude-swarmcns/.claude-plugin/icon.png",
    ):
        assert (ROOT / rel).is_file(), f"Missing official logo asset: {rel}"

    idx_html = (ROOT / "framework" / "site_assets" / "index.html").read_text(encoding="utf-8")
    css_txt = (ROOT / "framework" / "site_assets" / "styles.css").read_text(encoding="utf-8")
    assert "brand-wordmark-svg" in idx_html
    assert "#E2553F" in idx_html and "#0F1B2D" in idx_html
    assert "SwarmCNS™" in idx_html
    assert ".brand-svg-cns" in css_txt and "#E2553F" in css_txt


def test_v200_cns_defaults_doc20_and_licensing_guide(tmp_path: Path) -> None:
    import cns_doctor  # noqa: PLC0415
    import cns_init  # noqa: PLC0415

    # 1. Plain-English docs/LICENSING.md exists, covers Can/Cannot/Fair Source/future commercial products, and is linked in README
    lic_guide = ROOT / "docs" / "LICENSING.md"
    assert lic_guide.is_file()
    lic_txt = lic_guide.read_text(encoding="utf-8")
    assert "SwarmCNS™" in lic_txt
    assert "FSL-1.1-Apache-2.0" in lic_txt
    assert "support@swarmcns.ai" in lic_txt
    assert "What You CAN Do" in lic_txt
    assert "What You CANNOT Do" in lic_txt
    assert "Future Commercial & Premium Products" in lic_txt
    readme_txt = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/LICENSING.md" in readme_txt
    assert "support@swarmcns.ai" in readme_txt

    # 2. Fresh `cns init` creates cns/ (ZERO eos/), AGENTS.cns.example.md, .cursor/rules/cns.mdc, specs/EPIC_000_CNS
    fresh = tmp_path / "fresh_cns_repo"
    fresh.mkdir()
    subprocess.run(["git", "-C", str(fresh), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(fresh), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(fresh), "config", "user.email", "test@example.com"], check=True)
    (fresh / "README.md").write_text("# Fresh\n", encoding="utf-8")
    (fresh / ".cursor").mkdir()
    subprocess.run(["git", "-C", str(fresh), "add", "."], check=True)
    subprocess.run(["git", "-C", str(fresh), "commit", "-q", "-m", "init"], check=True)
    fake_home = tmp_path / "fake_home"
    fake_home.mkdir()

    init_res = cns_init.run_repo_init(fresh, yes=True, no_open=True, home_dir=fake_home, is_tty=False)
    assert init_res["ok"] is True, init_res
    assert (fresh / "cns" / "epic.py").is_file()
    assert (fresh / "AGENTS.cns.example.md").is_file()
    assert (fresh / ".cursor" / "rules" / "cns.mdc").is_file()
    assert (fresh / "specs" / "EPIC_000_CNS" / "_cns" / "EPIC.md").is_file()
    assert not (fresh / "eos").exists(), "Fresh cns init must not create legacy eos/ directory"

    # 3. `cns doctor` DOC-20 detects legacy EOS paths as info (never breaking strict) and `--fix-legacy-paths` migrates them
    legacy = tmp_path / "legacy_eos_repo"
    legacy.mkdir()
    subprocess.run(["git", "-C", str(legacy), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(legacy), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(legacy), "config", "user.email", "test@example.com"], check=True)
    (legacy / "eos").mkdir()
    (legacy / "eos" / "epic.py").write_text("# legacy stub\n", encoding="utf-8")
    (legacy / "eos" / "eos_repo_config.yaml").write_text("schema_version: 1\ntool_path: eos/epic.py\n", encoding="utf-8")
    (legacy / "AGENTS.eos.example.md").write_text("Use eos/epic.py\n", encoding="utf-8")
    (legacy / ".cursor" / "rules").mkdir(parents=True)
    (legacy / ".cursor" / "rules" / "eos.mdc").write_text("Run eos/epic.py\n", encoding="utf-8")
    (legacy / ".roo" / "rules").mkdir(parents=True)
    (legacy / ".roo" / "rules" / "eos.md").write_text("Run eos/epic.py\n", encoding="utf-8")
    (legacy / "specs").mkdir()
    (legacy / "specs" / "EOS_HOME.md").write_text("# Legacy Home\n", encoding="utf-8")

    rep_before = cns_doctor.run_doctor(legacy, include_global=False, check_epics=False, epic_mod=epic)
    assert "DOC-20" in rep_before["checks_executed"]
    doc20_before = [f for f in rep_before["findings"] if f["code"] == "DOC-20"]
    assert len(doc20_before) == 1
    assert doc20_before[0]["severity"] == "info"
    assert doc20_before[0]["auto_fixable"] is True

    rep_fixed = cns_doctor.run_doctor(
        legacy,
        include_global=False,
        check_epics=False,
        fix_legacy_paths=True,
        epic_mod=epic,
    )
    assert (legacy / "cns" / "epic.py").is_file()
    assert not (legacy / "eos").exists()
    assert (legacy / "cns" / "cns_repo_config.yaml").is_file()
    assert "tool_path: cns/epic.py" in (legacy / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8")
    assert (legacy / "AGENTS.cns.example.md").is_file()
    assert "cns/epic.py" in (legacy / "AGENTS.cns.example.md").read_text(encoding="utf-8")
    assert (legacy / ".cursor" / "rules" / "cns.mdc").is_file()
    assert (legacy / ".roo" / "rules" / "cns.md").is_file()
    assert (legacy / "specs" / "CNS_HOME.md").is_file()
    assert [f for f in rep_fixed["findings"] if f["code"] == "DOC-20"] == []
