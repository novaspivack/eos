"""Tests for crash-safe atomic writes, multi-stream discovery, EOS Site build/serve, and safe --upgrade."""

from __future__ import annotations

import http.client
import importlib.util
import json
import os
import stat
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import _atomic
import eos_config
import eos_site
import epic
import knowledge
import streams


def _load_installer():
    spec = importlib.util.spec_from_file_location("install", ROOT / "scripts" / "install.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_repo(tmp_path: Path) -> tuple[Path, Path]:
    """Build a multi-stream synthetic EOS repository (epics, specs, ideas, private CRM, watchlist, notes, KG)."""
    repo = tmp_path / "demo_repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
    (repo / ".gitignore").write_text("private/\n.eos-local/\n", encoding="utf-8")

    eos_dir = repo / "eos"
    eos_dir.mkdir()
    cfg_path = eos_dir / "eos_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: demo-workspace\n"
        "approval_authority: Test Owner\n"
        "epic_id:\n"
        "  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$\n"
        "  allow_lowercase_folder: false\n"
        "  logical_id_map: {}\n"
        "push_policy: no_push\n"
        "worktree:\n"
        "  enabled: false\n"
        "validate:\n"
        "  worktree_check: false\n"
        "  plugins: []\n"
        "render:\n"
        "  plugins: []\n"
        "brief:\n"
        "  footer_template: portable\n"
        "tool_path: eos/epic.py\n"
        "site:\n"
        "  title: Demo Workspace EOS\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Build Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs/IN-PROCESS\n"
        "    description: Active product and engineering epics.\n"
        "  - id: ideas\n"
        "    title: Ideas Backlog\n"
        "    kind: epic_stream\n"
        "    category: ideas\n"
        "    path: specs/DEFERRED/EPIC_049_IDE\n"
        "    description: Deferred product ideas and evaluations.\n"
        "  - id: watchlist\n"
        "    title: Tech Watchlist\n"
        "    kind: markdown_table\n"
        "    category: watchlist\n"
        "    path: notes/WATCHLIST.md\n"
        "    description: External tools and standards to monitor.\n"
        "  - id: notes\n"
        "    title: Notes\n"
        "    kind: markdown_dir\n"
        "    category: notes\n"
        "    path: notes\n"
        "    description: Living engineering and strategy notes.\n"
        "  - id: kg\n"
        "    title: Code Inventory\n"
        "    kind: knowledge_index\n"
        "    category: knowledge\n"
        "    path: .eos-knowledge\n"
        "    description: Federated lexical inventory.\n",
        encoding="utf-8",
    )

    # Local gitignored private stream (CRM)
    local_streams = eos_dir / "eos_local_streams.yaml"
    local_streams.write_text(
        "streams:\n"
        "  - id: crm\n"
        "    title: Founder CRM\n"
        "    kind: epic_stream\n"
        "    category: crm\n"
        "    path: private/CRM/EPIC_001_CRM\n"
        "    description: Confidential partner and investor outreach.\n",
        encoding="utf-8",
    )

    # Build Epic 1 with specs, decisions, dependency chain, XSS payload test, and stale evidence
    ep1_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_ALP"
    epic.init_epic(ep1_dir, "EPIC_001_ALP", "Alpha Core Engine", light=False, scope="Core matching and state engine.")
    ep1 = epic.load_epic(ep1_dir)
    (ep1_dir / "001_000_ALP_MASTER_ORCHESTRATION.md").write_text(
        "# EPIC_001_ALP — Alpha Core Engine\n\nMaster architecture and milestones.\n\n## Architecture\n\nSingle-owner state machines.\n",
        encoding="utf-8",
    )
    (ep1_dir / "specs").mkdir()
    (ep1_dir / "specs" / "001_001_ALP_API_SPEC.md").write_text(
        "# API Specification\n\nDefines REST endpoints and contracts.\n\n## Endpoints\n\n- `GET /health`\n",
        encoding="utf-8",
    )
    (ep1.eos / "DECISIONS.md").write_text(
        "# Decisions\n\n"
        "## D-20261201-01 — Adopt atomic writes\n"
        "- **Date:** 2026-12-01\n"
        "- **Status:** active\n"
        "- **Standing:** true\n"
        "- **Decision:** Route all single-file EOS writes through tempfile + fsync + os.replace.\n"
        "- **Supersedes:** []\n",
        encoding="utf-8",
    )
    epic.new_card(
        ep1, "S1-01", "Scaffold schema", "S1", None, "backend", None, "agent-a",
        [], ["D-20261201-01"], ["001_001_ALP_API_SPEC"], [], "Create initial tables.",
        status="done", tags=["core", "schema"],
    )
    epic.new_card(
        ep1, "S1-02", "Build API & </script><img src=x onerror=alert(1)>", "S1", None, "backend", None, "agent-b",
        ["S1-01"], ["D-20261201-01"], ["001_001_ALP_API_SPEC"], ["evidence/missing_proof.md"], "Implement API.",
        status="todo", tags=["api", "core"],
    )
    epic.new_card(
        ep1, "S1-03", "Run E2E verification", "S1", None, "qa", None, "verifier",
        ["S1-02"], [], [], [], "Verify end-to-end flows.",
        status="todo", tags=["qa"],
    )
    epic.set_status(
        ep1, "S1-03", "blocked", "Waiting on API decision",
        awaiting="owner", question="Approve rate-limit default?",
    )
    epic.render_epic(ep1)

    # Ideas Backlog Epic with cross-epic promotion
    ide_dir = repo / "specs" / "DEFERRED" / "EPIC_049_IDE"
    epic.init_epic(ide_dir, "EPIC_049_IDE", "Ideas Backlog", light=False, scope="Deferred future ideas.")
    ide_ep = epic.load_epic(ide_dir)
    epic.new_card(
        ide_ep, "IDE-01", "Visual EOS Dashboard", "IDE", None, None, None, None,
        [], [], [], [], "Render an HTML Kanban and DAG site.",
        status="deferred", tags=["dashboard", "ui"],
    )
    epic.set_status(
        ide_ep, "IDE-01", "moved", "Promoted to Alpha",
        moved_to="EPIC_001_ALP/S1-02",
    )
    epic.new_card(
        ide_ep, "IDE-02", "Local LLM Offline Evaluator", "IDE", None, None, None, None,
        [], [], [], [], "Benchmark local models for batch runs.",
        status="deferred", tags=["ai", "cost"],
    )

    # Private CRM Epic with overdue follow-up
    crm_dir = repo / "private" / "CRM" / "EPIC_001_CRM"
    epic.init_epic(crm_dir, "EPIC_001_CRM", "Confidential CRM", light=False, scope="Partner outreach.")
    crm_ep = epic.load_epic(crm_dir)
    epic.new_card(
        crm_ep, "CRM-01", "Acme Ventures Partner Intro", "CRM", None, None, None, None,
        [], [], [], [], "Follow up on seed partnership.",
        status="todo", tags=["investor", "secret-tag"],
        entity_type="investor", contact="SECRET_CONTACT_PERSON", org="Acme Ventures",
        pipeline_stage="awaiting_reply", last_touch="2026-11-20", next_due="2026-11-30",
        related=["EPIC_001_ALP/S1-02"],
    )

    # Notes & Watchlist Markdown
    notes_dir = repo / "notes"
    notes_dir.mkdir()
    (notes_dir / "WATCHLIST.md").write_text(
        "# Standards & Tech Watchlist\n\n"
        "## Active Watchlist\n\n"
        "| Item | Category | URL | Verdict | Notes |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| **Orchestra** | Agent Runner | https://github.com/Platform-Studio/orchestra | Selective Borrow | Atomic writes \\| Kanban UX (S1-02) |\n"
        "| **Web Bot Auth** | Standard | https://datatracker.ietf.org/doc/rfc9421/ | Watch | HTTP signatures |\n",
        encoding="utf-8",
    )
    (notes_dir / "ARCHITECTURE_NOTES.md").write_text(
        "---\n"
        "title: Architecture Scratchpad\n"
        "tags: [architecture, notes]\n"
        "---\n\n"
        "# Architecture Scratchpad\n\n"
        "References `S1-01` and `D-20261201-01`.\n",
        encoding="utf-8",
    )

    # Knowledge inventory
    src_dir = repo / "src"
    src_dir.mkdir()
    (src_dir / "engine.py").write_text("def run():\n    return True\n", encoding="utf-8")
    knowledge.inventory(repo, repo / ".eos-knowledge", ["src", "notes"])

    return repo, cfg_path


# ---------------------------------------------------------------------------
# 1. Crash-safe atomic writes
# ---------------------------------------------------------------------------

def test_atomic_write_text_and_json_preserve_prior_on_crash(tmp_path):
    target = tmp_path / "card.md"
    _atomic.atomic_write_text(target, "original-good-content\n")
    os.chmod(target, 0o640)

    def failing_writer(fh):
        fh.write("partial-corrupt-")
        raise RuntimeError("simulated mid-write crash")

    with pytest.raises(RuntimeError, match="simulated mid-write crash"):
        _atomic._atomic_write(target, "w", failing_writer, encoding="utf-8")

    # Prior file is untouched and no temp files remain
    assert target.read_text(encoding="utf-8") == "original-good-content\n"
    assert stat.S_IMODE(target.stat().st_mode) == 0o640
    assert list(tmp_path.glob(".eos-atomic.*.tmp")) == []

    # Subsequent atomic overwrite succeeds and preserves permissions
    _atomic.atomic_write_text(target, "updated-content\n")
    assert target.read_text(encoding="utf-8") == "updated-content\n"
    assert stat.S_IMODE(target.stat().st_mode) == 0o640

    jpath = tmp_path / "data.json"
    _atomic.atomic_write_json(jpath, {"ok": True})
    assert json.loads(jpath.read_text(encoding="utf-8")) == {"ok": True}


# ---------------------------------------------------------------------------
# 2. Multi-stream discovery, DAG, KG, and private-stream isolation
# ---------------------------------------------------------------------------

def test_collect_repo_snapshot_full_and_exclude_private(tmp_path):
    repo, cfg_path = _make_synthetic_repo(tmp_path)

    snap = streams.collect_repo_snapshot(
        repo,
        config_path=cfg_path,
        exclude_private=False,
        epic_mod=epic,
        today=date(2026, 12, 2),
    )

    stream_ids = [s["id"] for s in snap["streams"]]
    assert stream_ids == ["inbox", "epics", "ideas", "watchlist", "notes", "kg", "crm"]
    assert snap["meta"]["counts"]["epics"] == 3
    assert snap["meta"]["counts"]["decisions"] == 1
    assert snap["meta"]["counts"]["stale_evidence"] == 1
    assert snap["meta"]["counts"]["awaiting_owner"] == 1
    assert snap["meta"]["counts"]["overdue_ledger"] == 1

    # Verify DAG layout & critical path (S1-02 -> S1-03 are open chain)
    dag_by_uid = {n["uid"]: n for n in snap["dag"]["nodes"]}
    assert dag_by_uid["EPIC_001_ALP/S1-01"]["depth"] == 0
    assert dag_by_uid["EPIC_001_ALP/S1-02"]["depth"] == 1
    assert dag_by_uid["EPIC_001_ALP/S1-03"]["depth"] == 2
    assert dag_by_uid["EPIC_001_ALP/S1-02"]["critical_path"] is True
    assert dag_by_uid["EPIC_001_ALP/S1-03"]["critical_path"] is True

    # Cross-epic moved_to edge exists
    moved_edges = [e for e in snap["dag"]["edges"] if e["rel"] == "moved_to"]
    assert any(e["from"] == "EPIC_049_IDE/IDE-01" and e["to"] == "EPIC_001_ALP/S1-02" for e in moved_edges)

    # Watchlist table escaped pipe handled cleanly
    watch_items = [i for i in snap["items"] if i["stream_id"] == "watchlist"]
    assert len(watch_items) == 2
    assert watch_items[0]["title"] == "Orchestra"
    assert "Atomic writes | Kanban UX" in watch_items[0]["columns"]["Notes"]

    # Exclude private streams -> zero CRM leakage anywhere
    pub_snap = streams.collect_repo_snapshot(
        repo,
        config_path=cfg_path,
        exclude_private=True,
        epic_mod=epic,
        today=date(2026, 12, 2),
    )
    assert pub_snap["meta"]["private_streams_omitted"] == 1
    pub_blob = json.dumps(pub_snap)
    assert "SECRET_CONTACT_PERSON" not in pub_blob
    assert "Acme Ventures" not in pub_blob
    assert "EPIC_001_CRM" not in pub_blob


def test_auto_discovery_without_streams_config(tmp_path):
    repo, _ = _make_synthetic_repo(tmp_path)
    # Minimal config with no streams block
    minimal_cfg = repo / "eos" / "minimal_config.yaml"
    minimal_cfg.write_text("repo_id: auto-demo\napproval_authority: Owner\n", encoding="utf-8")

    snap = streams.collect_repo_snapshot(repo, config_path=minimal_cfg, epic_mod=epic)
    categories = {s["category"] for s in snap["streams"]}
    assert {"epics", "ideas", "crm", "watchlist", "notes"}.issubset(categories)
    assert snap["meta"]["counts"]["epics"] == 3


def test_specific_epic_stream_claims_epic_before_broader_epics_dir(tmp_path):
    repo, _ = _make_synthetic_repo(tmp_path)
    overlap_cfg = repo / "eos" / "overlap_config.yaml"
    overlap_cfg.write_text(
        "repo_id: overlap-demo\n"
        "approval_authority: Owner\n"
        "streams:\n"
        "  - id: all-specs\n"
        "    title: All Specs\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs\n"
        "  - id: ideas\n"
        "    title: Ideas Backlog\n"
        "    kind: epic_stream\n"
        "    category: ideas\n"
        "    path: specs/DEFERRED/EPIC_049_IDE\n",
        encoding="utf-8",
    )
    snap = streams.collect_repo_snapshot(repo, config_path=overlap_cfg, epic_mod=epic)
    by_id = {s["id"]: s for s in snap["streams"]}
    assert by_id["ideas"]["item_count"] == 2
    assert by_id["all-specs"]["item_count"] == 3


# ---------------------------------------------------------------------------
# 3. Static HTML site build & XSS script-breakout defense
# ---------------------------------------------------------------------------

def test_site_build_and_cli_xss_safe(tmp_path):
    repo, cfg_path = _make_synthetic_repo(tmp_path)
    out_dir = repo / ".eos-site"

    res = eos_site.build_site(repo, out_dir, config_path=cfg_path, epic_mod=epic)
    html_text = res["index_path"].read_text(encoding="utf-8")
    snap_json = json.loads(res["snapshot_path"].read_text(encoding="utf-8"))

    assert snap_json["meta"]["repo_id"] == "demo-workspace"
    assert 'id="inspectorDialog"' in html_text
    assert 'closedby="any"' in html_text
    assert 'meta name="color-scheme" content="light dark"' in html_text
    # Ensure raw </script> in card title was escaped so it cannot break out of inline script
    assert "</script><img" not in html_text
    assert "\\u003c/script\\u003e" in html_text

    # CLI end-to-end invocation with --exclude-private
    pub_out = repo / ".eos-site-public"
    env = dict(os.environ)
    env["EXAMPLE_EOS_CONFIG"] = str(cfg_path)
    proc = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "site",
            "build",
            "--repo",
            str(repo),
            "--out",
            str(pub_out),
            "--exclude-private",
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "built EOS site at" in proc.stdout
    pub_html = (pub_out / "index.html").read_text(encoding="utf-8")
    assert "SECRET_CONTACT_PERSON" not in pub_html


# ---------------------------------------------------------------------------
# 4. Read-only localhost live server
# ---------------------------------------------------------------------------

def test_live_server_loopback_only_and_read_only(tmp_path):
    repo, cfg_path = _make_synthetic_repo(tmp_path)

    with pytest.raises(ValueError, match="non-loopback"):
        eos_site.create_live_server(repo, host="0.0.0.0", port=0, config_path=cfg_path, epic_mod=epic)

    server = eos_site.create_live_server(repo, host="127.0.0.1", port=0, config_path=cfg_path, epic_mod=epic)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/")
        resp = conn.getresponse()
        body = resp.read().decode("utf-8")
        assert resp.status == 200
        assert resp.getheader("X-Content-Type-Options") == "nosniff"
        assert resp.getheader("X-Frame-Options") == "DENY"
        assert 'window.__EOS_LIVE_API__ = "/api/snapshot.json"' in body

        conn.request("GET", "/api/snapshot.json")
        resp = conn.getresponse()
        payload = json.loads(resp.read().decode("utf-8"))
        assert resp.status == 200
        assert payload["meta"]["repo_id"] == "demo-workspace"

        conn.request("GET", "/api/health")
        resp = conn.getresponse()
        health = json.loads(resp.read().decode("utf-8"))
        assert resp.status == 200
        assert health["read_only"] is True

        conn.request("POST", "/api/snapshot.json", body=b"{}")
        resp = conn.getresponse()
        resp.read()
        assert resp.status == 405
        conn.close()
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# 5. Safe non-destructive installer --upgrade
# ---------------------------------------------------------------------------

def test_installer_upgrade_preserves_project_config_and_agents_md(tmp_path):
    installer = _load_installer()

    # Refuses upgrade when eos/ doesn't exist yet
    with pytest.raises(FileNotFoundError):
        installer.upgrade(tmp_path)

    # Fresh install
    agents_md = tmp_path / "AGENTS.md"
    agents_md.write_text("My custom project rules.\n", encoding="utf-8")
    target = installer.install(tmp_path)

    # Customize project-owned config, local streams, ENV_PREFIX, and custom footer
    cfg = target / "eos_repo_config.yaml"
    cfg.write_text(cfg.read_text(encoding="utf-8").replace("example-project", "my-real-repo"), encoding="utf-8")
    local_streams = target / "eos_local_streams.yaml"
    local_streams.write_text("streams:\n  - id: crm\n    path: private/CRM\n", encoding="utf-8")
    env_prefix = target / "ENV_PREFIX"
    env_prefix.write_text("MYREPO\n", encoding="utf-8")
    custom_footer = target / "footers" / "portable.md"
    custom_footer.write_text("Custom project safety footer.\n", encoding="utf-8")

    # Simulate older pre-v0.7 install (no EOS_MANIFEST.json) with older epic.py and absent discipline doc
    (target / "EOS_MANIFEST.json").unlink(missing_ok=True)
    (target / "epic.py").write_text("# older version\n", encoding="utf-8")
    (target / "EPIC_DEVELOPMENT_DISCIPLINE.md").unlink()

    res = installer.upgrade(tmp_path)
    assert "epic.py" in res["updated"]
    assert "EPIC_DEVELOPMENT_DISCIPLINE.md" in res["updated"]
    assert "eos_repo_config.yaml" in res["preserved"]
    assert "eos_local_streams.yaml" in res["preserved"]
    assert "ENV_PREFIX" in res["preserved"]

    # Verify all project-owned files stayed 100% intact
    assert "my-real-repo" in cfg.read_text(encoding="utf-8")
    assert "private/CRM" in local_streams.read_text(encoding="utf-8")
    assert env_prefix.read_text(encoding="utf-8") == "MYREPO\n"
    assert custom_footer.read_text(encoding="utf-8") == "Custom project safety footer.\n"
    assert agents_md.read_text(encoding="utf-8") == "My custom project rules.\n"
    assert (target / "_atomic.py").is_file()
    assert (target / "streams.py").is_file()
    assert (target / "eos_site.py").is_file()
    assert (target / "site_assets" / "index.html").is_file()
    assert (target / "EOS_AGENT_RULES.md").is_file()
    assert (target / "EPIC_DEVELOPMENT_DISCIPLINE.md").is_file()
    assert (target / "eos_templates" / "EOS_HOME.md").is_file()
    assert (target / "eos_templates" / "WATCHLIST.md").is_file()


def test_strip_md_inline_preserves_underscores_in_identifiers_and_labeled_evidence(tmp_path):
    assert streams._strip_md_inline("**EPIC_001_P0V** `001_001_CFG` and _italic_") == "EPIC_001_P0V 001_001_CFG and italic"

    repo, cfg_path = _make_synthetic_repo(tmp_path)
    ep1 = epic.load_epic(repo / "specs" / "IN-PROCESS" / "EPIC_001_ALP")
    epic.new_card(
        ep1, "S1-04", "Verify labeled evidence", "S1", None, "qa", None, "verifier",
        [], [], [], ["spec:001_001_ALP_API_SPEC.md", "commit:deadbeef"], "Check evidence.",
        status="done",
    )
    snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, today=date(2026, 12, 2))
    s104 = next(i for i in snap["items"] if i["id"] == "S1-04")
    assert s104["stale_evidence"] is False


def test_installed_epic_site_build_resolves_owning_repo_from_foreign_git_cwd(tmp_path):
    """An installed `<repo>/eos/epic.py site build` invoked from a different Git repo resolves its own repo."""
    repo, cfg_path = _make_synthetic_repo(tmp_path)
    saved_cfg = cfg_path.read_text(encoding="utf-8")
    saved_local = (repo / "eos" / "eos_local_streams.yaml").read_text(encoding="utf-8")

    # Install/upgrade full EOS framework into `repo/eos/` (preserves our synthetic multi-stream config)
    installer = _load_installer()
    installer.upgrade(repo)
    cfg_path.write_text(saved_cfg, encoding="utf-8")
    (repo / "eos" / "eos_local_streams.yaml").write_text(saved_local, encoding="utf-8")

    # Create a completely separate Git repo to use as CWD
    foreign_repo = tmp_path / "foreign_repo"
    foreign_repo.mkdir()
    (foreign_repo / ".git").mkdir()

    out_dir = repo / ".eos-site-from-foreign-cwd"
    env = {k: v for k, v in os.environ.items() if not k.endswith("_EOS_CONFIG")}
    proc = subprocess.run(
        [
            sys.executable,
            str(repo / "eos" / "epic.py"),
            "site",
            "build",
            "--out",
            str(out_dir),
        ],
        cwd=str(foreign_repo),
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    snap = json.loads((out_dir / "snapshot.json").read_text(encoding="utf-8"))
    assert snap["meta"]["repo_id"] == "demo-workspace"
    assert Path(snap["meta"]["repo_root"]).resolve() == repo.resolve()
    assert snap["meta"]["counts"]["epics"] == 3
    assert all(not s.get("source_missing") for s in snap["streams"])


def test_site_build_explicit_repo_without_config_does_not_leak_foreign_config(tmp_path):
    """Targeting a repo without eos_repo_config.yaml auto-discovers it instead of loading a foreign config."""
    plain_repo = tmp_path / "plain_repo"
    plain_repo.mkdir()
    (plain_repo / ".git").mkdir()
    ep_dir = plain_repo / "specs" / "EPIC_001_PLN"
    epic.init_epic(ep_dir, "EPIC_001_PLN", "Plain Epic", light=False, scope="Auto-discovered epic.")
    ep = epic.load_epic(ep_dir)
    epic.new_card(ep, "S1-01", "First card", "S1", None, None, None, None, [], [], [], [], "Scope.", status="todo")

    out_dir = plain_repo / ".eos-site"
    env = {k: v for k, v in os.environ.items() if not k.endswith("_EOS_CONFIG")}
    proc = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "site",
            "build",
            "--repo",
            str(plain_repo),
            "--out",
            str(out_dir),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    snap = json.loads((out_dir / "snapshot.json").read_text(encoding="utf-8"))
    assert snap["meta"]["repo_id"] == "plain_repo"
    assert snap["meta"]["counts"]["epics"] == 1
    assert snap["meta"]["counts"]["cards"] == 1
    assert all(not s.get("source_missing") for s in snap["streams"])


def test_first_class_bug_cards_cli_validation_control_plane_and_snapshot(tmp_path):
    """Verify BUG-NN auto-ID, kind/severity validation, snapshot open_bugs counts, and control-plane bug capture."""
    import eos_control

    repo, cfg_path = _make_synthetic_repo(tmp_path)
    ep1_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_ALP"
    ep1 = epic.load_epic(ep1_dir)

    # 1. Create bug card via CLI `epic.py bug` (auto-generates BUG-01)
    env = dict(os.environ)
    env["EXAMPLE_EOS_CONFIG"] = str(cfg_path)
    proc = subprocess.run(
        [
            sys.executable,
            str(FRAMEWORK / "epic.py"),
            "bug",
            "--epic",
            str(ep1_dir),
            "--title",
            "DAG zoom floor blocks full-graph view",
            "--severity",
            "P0",
            "--scope",
            "Repro: open All Epics DAG and click Zoom Out.",
        ],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "created bug BUG-01 [P0]" in proc.stdout

    # 2. Strict schema validation accepts valid kind/severity and rejects invalid values
    cards, _ = epic.load_cards(ep1)
    assert "BUG-01" in cards
    assert epic.is_bug_card(cards["BUG-01"]) is True
    assert epic.bug_severity(cards["BUG-01"]) == "P0"
    assert epic.validate_card_schema(cards["BUG-01"]) == []

    with pytest.raises(epic.EosError, match="--severity"):
        epic.new_card(ep1, "BUG-99", "Bad sev", "BUG", kind="bug", severity="P9", scope="Nope.")
    with pytest.raises(epic.EosError, match="--kind"):
        epic.new_card(ep1, "S1-99", "Bad kind", "S1", kind="invalid_kind", scope="Nope.")

    # 3. Control plane `quick_capture_card` creates BUG-02 atomically with kind=bug, severity=P1
    pre_snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, today=date(2026, 12, 2))
    res = eos_control.execute_action(
        repo,
        pre_snap,
        "quick_capture_card",
        {
            "epic_id": "EPIC_001_ALP",
            "title": "KG newest-first mixed UTC and local clocks",
            "kind": "bug",
            "severity": "P1",
            "scope": "Normalize file mtime to local timezone.",
        },
        epic_mod=epic,
    )
    assert res["ok"] is True
    assert res["card_id"] == "BUG-02"

    # 4. Snapshot exposes open_bugs / total_bugs, is_bug, severity, and built site includes new UI hooks
    snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, today=date(2026, 12, 2))
    assert snap["meta"]["counts"]["open_bugs"] == 2
    assert snap["meta"]["counts"]["total_bugs"] == 2
    bug1 = next(i for i in snap["items"] if i["id"] == "BUG-01")
    assert bug1["is_bug"] is True
    assert bug1["severity"] == "P0"
    assert bug1["card_kind"] == "bug"
    assert "bug" in bug1["tags"]
    assert bug1["updated_at"]

    built = eos_site.build_site(repo, repo / ".eos-site-bugs", config_path=cfg_path, epic_mod=epic)
    html_text = built["index_path"].read_text(encoding="utf-8")
    assert 'id="cmdPalette"' in html_text
    assert 'rel="icon"' in html_text
    assert 'id="dagFit"' in html_text
    assert "pill-bug" in html_text
    assert 'placeholder="Search epics, cards, specs…"' in html_text


def test_audit_claims_evaluate_cleanly_and_detect_drifted_hashes(tmp_path):
    """Epics with _eos/audit/claims.yaml evaluate without parse errors, populate KG claim nodes, and flag hash drift."""
    import audit_state

    repo, cfg_path = _make_synthetic_repo(tmp_path)
    ep1_dir = repo / "specs" / "IN-PROCESS" / "EPIC_001_ALP"
    # Fix S1-02's intentional missing evidence so stale_evidence reflects only audit claims
    ev_file = ep1_dir / "evidence" / "missing_proof.md"
    ev_file.parent.mkdir(parents=True, exist_ok=True)
    ev_file.write_text("# Proof\n\n## Verified Finding\n\nAll invariants hold.\n", encoding="utf-8")

    valid_sha = audit_state.section_hash(
        ep1_dir, {"path": "evidence/missing_proof.md", "heading": "Verified Finding"}
    )
    audit_dir = ep1_dir / "_eos" / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    claims_path = audit_dir / "claims.yaml"
    claims_path.write_text(
        "schema_version: 1\n"
        "updated: '2026-12-03'\n"
        "claims:\n"
        "- id: CLM-001\n"
        "  title: Atomic write durability verified\n"
        "  aliases: [atomic]\n"
        "  verdict: established\n"
        "  resolution: answered\n"
        "  summary: Confirmed crash safety.\n"
        "  reuse: Safe to rely on.\n"
        "  remaining: none\n"
        "  owners: [S1-01]\n"
        "  papers: []\n"
        "  depends_on: []\n"
        "  refs:\n"
        "  - path: evidence/missing_proof.md\n"
        "    heading: Verified Finding\n"
        f"    sha256: {valid_sha}\n",
        encoding="utf-8",
    )

    # 1. Valid claim binding -> 0 parse errors, 0 stale evidence, KG claim node + edges present
    snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, today=date(2026, 12, 3))
    assert snap["audit"]["parse_errors"] == []
    assert snap["audit"]["stale_evidence"] == []
    claim_nodes = [n for n in snap["knowledge"]["nodes"] if n["kind"] == "claim"]
    assert len(claim_nodes) == 1
    assert claim_nodes[0]["id"] == "claim/EPIC_001_ALP/CLM-001"
    assert claim_nodes[0]["stale"] is False
    assert claim_nodes[0]["epic_num"] == 1
    edge_tuples = {(e["from"], e["to"], e["rel"]) for e in snap["knowledge"]["edges"]}
    assert ("claim/EPIC_001_ALP/CLM-001", "epic/EPIC_001_ALP", "belongs_to") in edge_tuples
    assert ("claim/EPIC_001_ALP/CLM-001", "card/EPIC_001_ALP/S1-01", "owned_by") in edge_tuples

    # 2. Mutate bound section -> stale claim detected by snapshot AND `epic.py stale --strict`
    ev_file.write_text("# Proof\n\n## Verified Finding\n\nModified text causing hash drift.\n", encoding="utf-8")
    snap_stale = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, today=date(2026, 12, 3))
    assert snap_stale["audit"]["parse_errors"] == []
    stale_claims = [s for s in snap_stale["audit"]["stale_evidence"] if s["kind"] == "claim"]
    assert len(stale_claims) == 1
    assert stale_claims[0]["uid"] == "EPIC_001_ALP/claim/CLM-001"
    assert any("stale reference" in r for r in stale_claims[0]["reasons"])

    proc = subprocess.run(
        [sys.executable, str(ROOT / "framework" / "epic.py"), "stale", "--strict", "--repo", str(repo)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1
    assert "EPIC_001_ALP/claim/CLM-001" in proc.stdout

    # 3. Malformed claims.yaml surfaces cleanly in parse_errors (never silently swallowed)
    claims_path.write_text("schema_version: 99\nclaims: not-a-list\n", encoding="utf-8")
    snap_bad = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, today=date(2026, 12, 3))
    assert any("EPIC_001_ALP audit:" in err for err in snap_bad["audit"]["parse_errors"])


def test_eos_repo_root_snapshot_has_zero_parse_errors_with_example_audit_claims():
    """Auto-discovering the EOS repository root excludes examples/ (BUG-01), while explicit examples/EPIC_001_DEM loads its audit claim with 0 parse errors."""
    snap = streams.collect_repo_snapshot(ROOT, epic_mod=epic)
    assert snap["audit"]["parse_errors"] == []
    assert snap["audit"]["stale_evidence"] == []
    assert not any(e["id"] == "EPIC_001_DEM" for e in snap["epics"])

    demo_snap = streams.collect_repo_snapshot(ROOT / "examples" / "EPIC_001_DEM", epic_mod=epic)
    assert demo_snap["audit"]["parse_errors"] == []
    assert demo_snap["audit"]["stale_evidence"] == []
    assert any(n["id"] == "claim/EPIC_001_DEM/DEMO-001" and not n["stale"] for n in demo_snap["knowledge"]["nodes"])



