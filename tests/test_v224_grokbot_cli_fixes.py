"""Regression tests for SwarmCNS v2.2.4 GrokBot CLI & concurrency fixes.

Covers:
1. INB-20261214-002 (P0): Concurrent `cns new --auto-id` / `cns card` / `cns bug` atomic ID
   allocation under `epic_lock` + `O_CREAT | O_EXCL` exclusive card creation + locked render/validate.
2. INB-20261214-004 (P1): Unified `--epic` resolution (explicit path, `specs/` subpaths, bare epic ID,
   `EPIC.md` `epic_id`/`id`, unique prefix, ambiguity error, and clear `Epic '...' not found` error)
   across `new`, `find`, `ready`, `claim`, `comment`, `release`, `status`, `validate`, and `checkpoint`.
3. INB-20261214-005 & INB-20261214-007 (P1/P2): `cns find --stream` matching derived epic slugs,
   configured stream IDs/titles, and epic IDs + `cns find:` / `cns state` / `cns brief` branding.
4. INB-20261214-009 (P2): `--reopen` on `done`, `moved`, `deferred`, and `dropped` cards to active
   statuses (`todo`, `in_progress`, `blocked`), auto-clearing stale owner/agent/started on `todo`.
"""

from __future__ import annotations

import concurrent.futures
import importlib.util
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_recall  # noqa: E402
import epic as epic_mod  # noqa: E402

EPIC_PY = FRAMEWORK / "epic.py"


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.setenv("CNS_CONFIG", "")
    monkeypatch.delenv("CNS_CONFIG", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _install(repo: Path) -> None:
    spec = importlib.util.spec_from_file_location("cns_install_script", ROOT / "scripts" / "install.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.install(repo, with_starter=False)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _make_repo(tmp_path: Path, name: str = "repo", *, init_git: bool = True) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    if init_git:
        _git(repo, "init", "-b", "main")
        _git(repo, "config", "user.email", "tester@example.com")
        _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.eos-local/\n.eos-board/\n", encoding="utf-8")
    _install(repo)
    return repo


def _run(cwd: Path, *argv: str, env_override: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    return subprocess.run(
        [sys.executable, str(EPIC_PY), *argv],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


# ---------------------------------------------------------------------------
# 1. P0 INB-20261214-002: Concurrent `cns new --auto-id` / `card` / `bug`
# ---------------------------------------------------------------------------


def test_concurrent_8_processes_auto_id_new_and_bug_no_overwrites(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    ep_dir = repo / "specs" / "EPIC_006_OPS_OPS"
    epic_mod.init_epic(ep_dir, "EPIC_006_OPS", "Concurrent Ops", light=False, scope="Concurrency tests")
    ep = epic_mod.load_epic(ep_dir)
    # Pre-seed S1-01..S1-05 so concurrent calls start at S1-06 like the GrokBot repro.
    for i in range(1, 6):
        epic_mod.new_card(
            ep,
            f"S1-{i:02d}",
            f"Seed {i}",
            "S1",
            scope="seed",
            acceptance="done",
        )

    n_workers = 8
    barrier = threading.Barrier(n_workers)
    env_sub = {"HOME": str(tmp_path / "isolated_home"), "CNS_GLOBAL_HOME": str(tmp_path / "isolated_home" / ".cns")}

    def _spawn_new(idx: int) -> subprocess.CompletedProcess[str]:
        barrier.wait(timeout=15)
        return _run(
            repo,
            "new",
            "--epic",
            "specs/EPIC_006_OPS_OPS",
            "--auto-id",
            "--stage",
            "S1",
            "--title",
            f"concurrent worker {idx}",
            "--scope",
            f"scope {idx}",
            "--acceptance",
            f"acc {idx}",
            "--json",
            env_override=env_sub,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=n_workers) as pool:
        results = list(pool.map(_spawn_new, range(n_workers)))

    for idx, proc in enumerate(results):
        assert proc.returncode == 0, f"worker {idx} failed: rc={proc.returncode} stderr={proc.stderr} stdout={proc.stdout}"

    assigned_ids = [json.loads(p.stdout)["cards"][0]["id"] for p in results]
    assert len(set(assigned_ids)) == n_workers, f"duplicate IDs assigned: {assigned_ids}"
    assert sorted(assigned_ids) == [f"S1-{n:02d}" for n in range(6, 6 + n_workers)]

    # Verify every single created card file is intact with its matching distinct title.
    titles_on_disk = set()
    for cid in assigned_ids:
        card_path = ep.work / f"{cid}.md"
        assert card_path.is_file()
        parsed = epic_mod.parse_card(card_path)
        assert not parsed.error
        titles_on_disk.add(parsed.title)
    assert titles_on_disk == {f"concurrent worker {idx}" for idx in range(n_workers)}

    # Also test 4 parallel `cns bug` subprocesses on the same epic.
    bug_workers = 4
    bug_barrier = threading.Barrier(bug_workers)

    def _spawn_bug(idx: int) -> subprocess.CompletedProcess[str]:
        bug_barrier.wait(timeout=15)
        return _run(
            repo,
            "bug",
            "--epic",
            "EPIC_006_OPS",
            "--title",
            f"concurrent bug {idx}",
            "--scope",
            f"bug scope {idx}",
            "--acceptance",
            f"bug acc {idx}",
            "--json",
            env_override=env_sub,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=bug_workers) as pool:
        bug_results = list(pool.map(_spawn_bug, range(bug_workers)))

    for idx, proc in enumerate(bug_results):
        assert proc.returncode == 0, f"bug worker {idx} failed: {proc.stderr}"
    bug_ids = [json.loads(p.stdout)["cards"][0]["id"] for p in bug_results]
    assert sorted(bug_ids) == [f"BUG-{n:02d}" for n in range(1, 1 + bug_workers)]

    rep = epic_mod.validate(epic_mod.load_epic(ep_dir), strict=True)
    assert rep.ok, f"validate --strict failed after concurrent writes: errors={rep.errors} currency={rep.currency}"


def test_new_card_exclusive_creation_refuses_overwrite_and_batch_json(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    ep_dir = repo / "specs" / "EPIC_001_EXC_TEST"
    epic_mod.init_epic(ep_dir, "EPIC_001_EXC", "Exclusive Test", light=False, scope="Exclusive test")
    ep = epic_mod.load_epic(ep_dir)

    p1 = epic_mod.new_card(ep, "S1-01", "Original card", "S1", scope="keep me")
    with pytest.raises(epic_mod.CnsError, match="already exists"):
        epic_mod.new_card(ep, "S1-01", "Overwrite attempt", "S1", scope="bad")
    assert epic_mod.parse_card(p1).title == "Original card"

    batch = json.dumps([
        {"title": "Batch auto 1", "stage": "S1", "auto_id": True, "scope": "s1", "acceptance": "a1"},
        {"title": "Batch auto 2", "stage": "S1", "auto_id": True, "scope": "s2", "acceptance": "a2"},
    ])
    proc = _run(repo, "card", "--epic", "EPIC_001_EXC", "--batch-json", batch, "--json")
    assert proc.returncode == 0, proc.stderr
    ids = [c["id"] for c in json.loads(proc.stdout)["cards"]]
    assert ids == ["S1-02", "S1-03"]


# ---------------------------------------------------------------------------
# 2. P1 INB-20261214-004: Bare `--epic` IDs across all CLI commands
# ---------------------------------------------------------------------------


def test_bare_epic_id_works_across_all_cli_commands_and_subpaths(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    ep_dir = repo / "specs" / "EPIC_002_AEX_AGENT_EXCHANGE"
    epic_mod.init_epic(ep_dir, "EPIC_002_AEX", "Agent Exchange", light=False, scope="Bare ID test")
    # Also test a nested EPIC under specs/INCOMPLETE/IN-PROCESS with custom `epic_id` in EPIC.md.
    nested_dir = repo / "specs" / "INCOMPLETE" / "IN-PROCESS" / "EPIC_009_NST_CUSTOM"
    epic_mod.init_epic(nested_dir, "EPIC_009_NST", "Nested Epic", light=False, scope="Nested test")
    nested_md = nested_dir / "_cns" / "EPIC.md"
    nested_md.write_text(
        nested_md.read_text(encoding="utf-8").replace("id: EPIC_009_NST\n", "id: EPIC_009_NST\nepic_id: CUSTOM_NESTED_ID\n"),
        encoding="utf-8",
    )

    # 1. new
    r_new = _run(
        repo,
        "new",
        "--epic",
        "EPIC_002_AEX",
        "--auto-id",
        "--stage",
        "S1",
        "--title",
        "Bare epic test card",
        "--scope",
        "test scope",
        "--acceptance",
        "test acceptance",
    )
    assert r_new.returncode == 0, r_new.stderr

    # 2. find
    r_find = _run(repo, "find", "--epic", "EPIC_002_AEX", "--json")
    assert r_find.returncode == 0, r_find.stderr
    assert [m["uid"] for m in json.loads(r_find.stdout)["matches"]] == ["EPIC_002_AEX/S1-01"]

    # 3. ready (also test lowercase bare ID)
    r_ready = _run(repo, "ready", "--epic", "epic_002_aex", "--json")
    assert r_ready.returncode == 0, r_ready.stderr
    assert [c["id"] for c in json.loads(r_ready.stdout)["cards"]] == ["S1-01"]

    # 4. claim
    r_claim = _run(repo, "claim", "S1-01", "--epic", "EPIC_002_AEX", "--agent", "bot-a", "--json")
    assert r_claim.returncode == 0, r_claim.stderr
    assert json.loads(r_claim.stdout)["status"] == "in_progress"

    # 5. comment
    r_comment = _run(repo, "comment", "S1-01", "--epic", "EPIC_002_AEX", "--by", "bot-a", "--message", "Progress note")
    assert r_comment.returncode == 0, r_comment.stderr

    # 6. status
    r_status = _run(repo, "status", "S1-01", "blocked", "--epic", "EPIC_002_AEX", "--note", "Waiting on test")
    assert r_status.returncode == 0, r_status.stderr

    # 7. release
    r_release = _run(repo, "release", "S1-01", "--epic", "EPIC_002_AEX", "--agent", "bot-a", "--status", "done", "--note", "Done")
    assert r_release.returncode == 0, r_release.stderr

    # 8. validate
    r_val = _run(repo, "validate", "--epic", "EPIC_002_AEX")
    assert r_val.returncode == 0, r_val.stderr + r_val.stdout

    # 9. checkpoint (also test unique prefix EPIC_002)
    r_ckpt = _run(repo, "checkpoint", "--epic", "EPIC_002")
    assert r_ckpt.returncode == 0, r_ckpt.stderr + r_ckpt.stdout

    # Nested custom epic_id resolution
    r_nested = _run(repo, "validate", "--epic", "CUSTOM_NESTED_ID")
    assert r_nested.returncode == 0, r_nested.stderr + r_nested.stdout

    # Missing bare epic ID -> clear not-found error (not "has no _cns/ folder")
    r_miss = _run(repo, "ready", "--epic", "EPIC_999_MISSING")
    assert r_miss.returncode != 0
    assert "Epic 'EPIC_999_MISSING' not found" in r_miss.stderr

    # Ambiguous prefix -> fails loudly with candidate list
    epic_mod.init_epic(repo / "specs" / "EPIC_002_OPS_OTHER", "EPIC_002_OPS", "Other 002", light=False, scope="Ambiguous")
    r_amb = _run(repo, "ready", "--epic", "EPIC_002")
    assert r_amb.returncode != 0
    assert "ambiguous" in r_amb.stderr.lower()
    assert "EPIC_002_AEX" in r_amb.stderr and "EPIC_002_OPS" in r_amb.stderr


# ---------------------------------------------------------------------------
# 3. P1 INB-20261214-005 & P2 INB-20261214-007: `cns find --stream` & branding
# ---------------------------------------------------------------------------


def test_cns_find_stream_resolution_and_cns_branding(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_data["streams"] = [
        {
            "id": "docs_stream",
            "title": "Docs Stream",
            "path": "specs/EPIC_005_DOC_DOCS",
            "visibility": "public",
        }
    ]
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    scn_dir = repo / "specs" / "EPIC_001_SCN_SWARMCNS"
    epic_mod.init_epic(scn_dir, "EPIC_001_SCN", "SwarmCNS Core", light=False, scope="SwarmCNS")
    scn_ep = epic_mod.load_epic(scn_dir)
    epic_mod.new_card(scn_ep, "S1-01", "Open SwarmCNS task", "S1", scope="s", acceptance="a")
    epic_mod.new_card(scn_ep, "S1-02", "Done SwarmCNS task", "S1", status="done", scope="s", acceptance="a")

    doc_dir = repo / "specs" / "EPIC_005_DOC_DOCS"
    epic_mod.init_epic(doc_dir, "EPIC_005_DOC", "Documentation", light=False, scope="Docs")
    doc_ep = epic_mod.load_epic(doc_dir)
    epic_mod.new_card(doc_ep, "S1-01", "Docs stream card", "S1", scope="s", acceptance="a")

    # 1. `--stream swarmcns` matches trailing slug from EPIC_001_SCN_SWARMCNS
    r_slug = _run(repo, "find", "--stream", "swarmcns", "--status", "open")
    assert r_slug.returncode == 0, r_slug.stderr
    assert "cns find: 1 match(es)" in r_slug.stdout
    assert "eos find:" not in r_slug.stdout
    assert "EPIC_001_SCN/S1-01" in r_slug.stdout
    assert "EPIC_001_SCN/S1-02" not in r_slug.stdout

    # 2. `--stream EPIC_001_SCN` matches owning epic ID
    r_ep_id = _run(repo, "find", "--stream", "EPIC_001_SCN", "--status", "open", "--json")
    assert r_ep_id.returncode == 0, r_ep_id.stderr
    assert [m["uid"] for m in json.loads(r_ep_id.stdout)["matches"]] == ["EPIC_001_SCN/S1-01"]

    # 3. Configured stream ID and title both match
    for stream_query in ("docs_stream", "Docs Stream"):
        r_cfg = _run(repo, "find", "--stream", stream_query, "--json")
        assert r_cfg.returncode == 0, r_cfg.stderr
        assert [m["uid"] for m in json.loads(r_cfg.stdout)["matches"]] == ["EPIC_005_DOC/S1-01"]

    # 4. `cns find --epics` prefix is `cns find --epics:` (not `eos find --epics:`)
    r_epics = _run(repo, "find", "--epics")
    assert r_epics.returncode == 0, r_epics.stderr
    assert "cns find --epics:" in r_epics.stdout
    assert "eos find" not in r_epics.stdout

    # 5. `state --print` and `brief` avoid leftover `framework/epic.py` / `via eos recall`
    r_state = _run(repo, "state", "--epic", "EPIC_001_SCN", "--print")
    assert r_state.returncode == 0, r_state.stderr
    assert "framework/epic.py" not in r_state.stdout

    r_brief = _run(repo, "brief", "S1-01", "--epic", "EPIC_001_SCN")
    assert r_brief.returncode == 0, r_brief.stderr
    assert "framework/epic.py" not in r_brief.stdout
    assert "via eos recall" not in r_brief.stdout


# ---------------------------------------------------------------------------
# 4. P2 INB-20261214-009: Reopen done / deferred / dropped / moved cards
# ---------------------------------------------------------------------------


def test_reopen_done_deferred_dropped_cards_and_auto_clear_on_todo(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    ep_dir = repo / "specs" / "EPIC_004_RPN_REOPEN"
    epic_mod.init_epic(ep_dir, "EPIC_004_RPN", "Reopen Test", light=False, scope="Reopen test")
    ep = epic_mod.load_epic(ep_dir)

    ev_file = repo / "proof.txt"
    ev_file.write_text("evidence\n", encoding="utf-8")

    # Card 1: done card with owner, agent, started, and evidence -> reopen to todo
    epic_mod.new_card(
        ep,
        "S1-01",
        "Done card to reopen",
        "S1",
        owner="worker-a",
        evidence=["proof.txt"],
        scope="s",
        acceptance="a",
    )
    epic_mod.set_status(ep, "S1-01", "in_progress", "working", agent="worker-a", started="2026-12-14 10:00")
    epic_mod.set_status(ep, "S1-01", "done", "finished")
    assert epic_mod.parse_card(ep.work / "S1-01.md").evidence_hashes

    r_reopen = _run(
        repo,
        "status",
        "S1-01",
        "todo",
        "--epic",
        "EPIC_004_RPN",
        "--reopen",
        "--note",
        "Reopened due to regression",
    )
    assert r_reopen.returncode == 0, r_reopen.stderr + r_reopen.stdout
    c1 = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c1.status == "todo"
    assert c1.opt("owner") is None
    assert "owner" in c1.meta  # REQUIRED_KEYS preserved as `owner: null`
    assert c1.opt("agent") is None
    assert c1.opt("started") is None
    assert c1.opt("completed_by") is None
    assert c1.evidence_hashes == {}
    assert not epic_mod.validate_card_schema(c1, repo_root=repo)
    assert "(reopened from done)" in c1.body

    # Card 2: done -> blocked with --reopen clears completion metadata too
    epic_mod.new_card(ep, "S1-02", "Done to blocked", "S1", evidence=["proof.txt"], scope="s", acceptance="a")
    epic_mod.set_status(ep, "S1-02", "done", "finished", agent="worker-b")
    r_blk = _run(
        repo,
        "status",
        "S1-02",
        "blocked",
        "--epic",
        "EPIC_004_RPN",
        "--reopen",
        "--note",
        "Blocked on upstream",
    )
    assert r_blk.returncode == 0, r_blk.stderr
    c2 = epic_mod.parse_card(ep.work / "S1-02.md")
    assert c2.status == "blocked"
    assert c2.evidence_hashes == {}
    assert c2.opt("completed_by") is None

    # Card 3: deferred -> in_progress with explicit --agent keeps agent
    epic_mod.new_card(ep, "S1-03", "Deferred card", "S1", status="deferred", scope="s", acceptance="a")
    r_def = _run(
        repo,
        "status",
        "S1-03",
        "in_progress",
        "--epic",
        "EPIC_004_RPN",
        "--reopen",
        "--agent",
        "bot-b",
        "--note",
        "Resuming",
    )
    assert r_def.returncode == 0, r_def.stderr
    c3 = epic_mod.parse_card(ep.work / "S1-03.md")
    assert c3.status == "in_progress" and c3.opt("agent") == "bot-b"

    # Card 4: dropped -> todo
    epic_mod.new_card(ep, "S1-04", "Dropped card", "S1", status="dropped", scope="s", acceptance="a")
    r_drp = _run(repo, "status", "S1-04", "todo", "--epic", "EPIC_004_RPN", "--reopen", "--note", "Reviving")
    assert r_drp.returncode == 0, r_drp.stderr
    assert epic_mod.parse_card(ep.work / "S1-04.md").status == "todo"

    # Negative: --reopen on an already-todo card or targeting terminal status fails
    r_bad_src = _run(repo, "status", "S1-04", "in_progress", "--epic", "EPIC_004_RPN", "--reopen", "--note", "No")
    assert r_bad_src.returncode != 0
    r_bad_dst = _run(repo, "status", "S1-04", "done", "--epic", "EPIC_004_RPN", "--reopen", "--note", "No")
    assert r_bad_dst.returncode != 0

    assert epic_mod.validate(epic_mod.load_epic(ep_dir)).ok


def test_find_stream_incremental_refresh_after_epic_md_stream_change(tmp_path: Path) -> None:
    """Editing EPIC.md stream: front-matter triggers incremental card re-indexing without --rebuild."""
    repo = _make_repo(tmp_path, "stream_inc_repo")
    ep_dir = repo / "specs" / "EPIC_007_STM"
    epic_mod.init_epic(ep_dir, "EPIC_007_STM", "Stream Change Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_md = ep.work.parent / "EPIC.md"
    orig = epic_md.read_text(encoding="utf-8")
    epic_md.write_text(orig.replace("status: active\n", "status: active\nstream: alpha\n", 1), encoding="utf-8")
    epic_mod.new_card(ep, "S1-01", "Tracked card", "S1", scope="s", acceptance="a")

    r1 = cns_recall.search_cards_index(repo, stream="alpha")
    assert [m["card_id"] for m in r1["matches"]] == ["S1-01"]

    # Update EPIC.md stream: alpha -> beta_stream without touching the card file or repo config
    updated = epic_md.read_text(encoding="utf-8").replace("stream: alpha\n", "stream: beta_stream\n", 1)
    epic_md.write_text(updated, encoding="utf-8")
    st = epic_md.stat()
    os.utime(epic_md, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))

    r_beta = cns_recall.search_cards_index(repo, stream="beta_stream")
    assert [m["card_id"] for m in r_beta["matches"]] == ["S1-01"]
    r_alpha = cns_recall.search_cards_index(repo, stream="alpha")
    assert r_alpha["matches"] == []


def test_intake_drop_and_resolve_frontmatter_pass_strict_validation(tmp_path: Path) -> None:
    """Intake drop + routing metadata + intake resolve frontmatter keys all pass strict validation."""
    import re
    import cns_intake

    repo = _make_repo(tmp_path, "intake_strict_repo")

    drop = cns_intake.create_intake_drop(
        repo,
        title="External bot bug report",
        body="Steps to reproduce",
        source_channel="mcp",
        sender="grokbot",
        sender_email="bot@example.com",
        reply_to="reply@example.com",
        department="engineering",
        source_ref="x:12345",
        suggested_stream="bugs",
        target_stream="inbox",
        caller_identity="grokbot",
        notify_board=False,
    )
    card_id = drop["card_id"]
    card_path = Path(drop["path"])
    inbox_dir = card_path.parent.parent.parent
    card1 = epic_mod.parse_card(card_path)
    assert epic_mod.validate_card_schema(card1, repo_root=repo) == []
    ep = epic_mod.load_epic(inbox_dir, repo_root=repo)
    vr1 = epic_mod.validate(ep, strict=True)
    assert [e for e in vr1.errors if card_id in e] == [], f"Card errors after drop: {vr1.errors}"

    res = cns_intake.resolve_intake_card(
        repo,
        card_id=card_id,
        resolution_kind="resolved",
        resolution_note="Fixed in v2.2.4",
        reply_url="https://github.com/swarmcns/swarmcns/releases/tag/v2.2.4",
        actor="coordinator",
    )
    assert res["ok"] is True
    card2 = epic_mod.parse_card(card_path)
    assert card2.status == "done"
    assert card2.meta["resolution"] == "resolved"
    assert card2.meta["resolved_by"] == "coordinator"
    assert epic_mod.validate_card_schema(card2, repo_root=repo) == []
    ep2 = epic_mod.load_epic(inbox_dir, repo_root=repo)
    vr2 = epic_mod.validate(ep2, strict=True)
    assert [e for e in vr2.errors if card_id in e] == [], f"Card errors after resolve: {vr2.errors}"

    # Structural ratchet: every frontmatter key assigned in framework/cns_intake.py is in KNOWN_CARD_FIELDS
    src = (Path(__file__).resolve().parent.parent / "framework" / "cns_intake.py").read_text(encoding="utf-8")
    assigned_keys = set(re.findall(r'(?:frontmatter|fm_obj)\[["\']([a-z0-9_]+)["\']\]\s*=', src))
    missing = sorted(assigned_keys - set(epic_mod.KNOWN_CARD_FIELDS))
    assert not missing, f"cns_intake.py writes card frontmatter keys missing from KNOWN_CARD_FIELDS: {missing}"


