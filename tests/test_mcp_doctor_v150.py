"""Integration, security, and hygiene tests for EOS v1.5.0 MCP & Doctor wiring (EPIC_024_WKT + EPIC_023_TOP)."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_device  # noqa: E402
import cns_doctor  # noqa: E402
import cns_finops  # noqa: E402
import cns_mcp  # noqa: E402
import cns_privacy  # noqa: E402
import cns_rewind  # noqa: E402
import cns_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_home_and_caches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _create_repo(
    tmp_path: Path,
    name: str = "v150_repo",
    *,
    multi_user: bool = False,
) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "app" / "extra.py").write_text("VALUE = 2\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")

    install_mod.install(repo)
    (repo / ".gitignore").write_text(
        "\n".join(cns_doctor.REQUIRED_GITIGNORE_ENTRIES) + "\n",
        encoding="utf-8",
    )

    if multi_user:
        cfg_path = repo / "cns" / "cns_repo_config.yaml"
        raw_cfg = cfg_path.read_text(encoding="utf-8")
        cfg_path.write_text(
            raw_cfg.rstrip()
            + "\n\nteam:\n  mode: multi_user\n  leader: alice\n  require_signed_board: false\n"
            + "  members:\n    - uid: alice\n      handle: alice\n      role: leader\n"
            + "      git_emails: [alice@example.com]\n"
            + "    - uid: bob\n      handle: bob\n      role: member\n"
            + "      git_emails: [bob@example.com]\n",
            encoding="utf-8",
        )

    ep_dir = repo / "specs" / "EPIC_001_V15"
    epic_mod.init_epic(
        ep_dir,
        "EPIC_001_V15",
        "v1.5.0 Test Epic",
        light=False,
        scope="Test epic for MCP and Doctor v1.5.0 wiring",
    )
    ep = epic_mod.load_epic(ep_dir)
    for cid, fname, title in (
        ("S1-01", "app/core.py", "Implement core change"),
        ("S1-02", "app/extra.py", "Implement extra change"),
    ):
        epic_mod.new_card(
            ep,
            cid,
            title,
            "S1",
            depends_on=[],
            decisions=[],
            spec=[],
            evidence=[fname],
            scope=f"Work on {fname}",
            owns_paths=[fname],
            created_by="alice" if multi_user else None,
        )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial clean repo")
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return repo, ep


def _call_tool(
    server: cns_mcp.EosMcpServer,
    name: str,
    arguments: dict[str, Any] | None = None,
    req_id: int = 1,
) -> tuple[bool, dict[str, Any]]:
    resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments if arguments is not None else {}},
        }
    )
    assert resp is not None
    assert "result" in resp, f"Unexpected JSON-RPC error: {resp}"
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res["isError"]), payload


# ---------------------------------------------------------------------------
# 1. _validate_worktree_arg() sibling/IDE external worktrees & safety checks
# ---------------------------------------------------------------------------


def test_validate_worktree_arg_accepts_sibling_and_ide_worktrees_and_rejects_unsafe(
    tmp_path: Path,
) -> None:
    repo, _ = _create_repo(tmp_path, name="wt_val_repo")

    sibling_wt = tmp_path / "wt_val_repo-wt-s1-01"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_001_V15/S1-01", str(sibling_wt), "HEAD")

    ide_wt = tmp_path / ".gemini" / "antigravity" / "worktrees" / "ide-session-1"
    ide_wt.parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "worktree", "add", "-b", "antigravity/ide-1", str(ide_wt), "HEAD")

    unregistered_dir = tmp_path / "unregistered_outside"
    unregistered_dir.mkdir()
    foreign_repo = tmp_path / "foreign_repo"
    foreign_repo.mkdir()
    _git(foreign_repo, "init", "-b", "main")

    assert cns_mcp._validate_worktree_arg(repo, str(sibling_wt)) == str(sibling_wt.resolve())
    assert cns_mcp._validate_worktree_arg(repo, str(ide_wt)) == str(ide_wt.resolve())
    assert cns_mcp._validate_worktree_arg(repo, "auto", allow_auto=True) == "auto"

    for bad in (
        "../wt_val_repo-wt-s1-01",
        f"{sibling_wt}/../unregistered_outside",
        "~/secret_dir",
        "bad\x00path",
        "bad\npath",
        str(unregistered_dir),
        str(foreign_repo),
    ):
        with pytest.raises(ValueError):
            cns_mcp._validate_worktree_arg(repo, bad)


# ---------------------------------------------------------------------------
# 2. New MCP tools across readonly / cos / full + rewind + gc + auto-claim
# ---------------------------------------------------------------------------


def test_new_mcp_tools_profiles_worktrees_rewind_and_gc(tmp_path: Path) -> None:
    repo, ep = _create_repo(tmp_path, name="mcp_v150_repo")
    wt_ide = tmp_path / ".gemini" / "antigravity" / "worktrees" / "ide-s1-02"
    wt_ide.parent.mkdir(parents=True, exist_ok=True)
    _git(repo, "worktree", "add", "-b", "antigravity/s1-02", str(wt_ide), "HEAD")

    # Dirty _cns/ inside linked IDE worktree triggers split_brain_eos_diff
    (wt_ide / "specs" / "EPIC_001_V15" / "_cns" / "split_note.md").write_text(
        "split-brain edit\n", encoding="utf-8"
    )

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly", agent="ro-agent")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="cos-agent")
    full_srv = cns_mcp.EosMcpServer(repo, profile="full", agent="worker-1")

    # 1. Read-tier tools work in readonly (and cos/full), while mutating tools are denied in readonly
    is_err, wt_list = _call_tool(ro_srv, "cns_list_worktrees", {})
    assert is_err is False
    assert wt_list["count"] == 2
    linked = [w for w in wt_list["worktrees"] if w["is_linked"]]
    assert len(linked) == 1
    assert linked[0]["provider"] == "antigravity"
    assert linked[0]["split_brain_eos_diff"] is True

    is_err, wt_stat = _call_tool(ro_srv, "cns_worktree_status", {"worktree": str(wt_ide)})
    assert is_err is False
    assert wt_stat["exists"] is True
    assert wt_stat["split_brain_eos_diff"] is True
    assert wt_stat["merge_verified"] is False

    is_err, lb_ro = _call_tool(ro_srv, "cns_finops_leaderboard", {})
    assert is_err is False
    assert "summary" in lb_ro and "rows" in lb_ro

    for mut_tool, mut_args in (
        ("cns_rewind_card", {"card_id": "S1-01"}),
        ("cns_worktree_gc", {}),
    ):
        is_err, denied = _call_tool(ro_srv, mut_tool, mut_args)
        assert is_err is True
        assert denied["error_type"] == "ProfileDeniedError"
        assert denied["gate_decision"] == "deny_profile"

    # Clean up split-brain file so wt_ide is clean for merge & gc test
    (wt_ide / "specs" / "EPIC_001_V15" / "_cns" / "split_note.md").unlink()

    # 2. Claim S1-01 with worktree="auto" on full profile -> spawns sibling worktree + stamps ref
    is_err, claim_res = _call_tool(full_srv, "cns_claim", {"card_id": "S1-01", "worktree": "auto"})
    assert is_err is False, claim_res
    assert claim_res["status"] == "in_progress"
    assert claim_res["claim_epoch"] == 1
    spawned_wt = Path(claim_res["worktree"])
    assert spawned_wt.is_dir()
    assert spawned_wt != repo.resolve()

    # Make dirty uncommitted change + verify log in spawned worktree
    (spawned_wt / "app" / "core.py").write_text("VALUE = 999\n# token=sk-secret1234567890abcdefghij\n", encoding="utf-8")
    vlog = repo / "verify-S1-01.log"
    vlog.write_text("Status: PASSED\nCommand: pytest\n", encoding="utf-8")

    # Rejects human-only allow_primary_reset parameter via strict schema
    is_err, bad_rewind = _call_tool(
        cos_srv,
        "cns_rewind_card",
        {"card_id": "S1-01", "allow_primary_reset": True},
    )
    assert is_err is True
    assert bad_rewind["error_type"] == "InvalidArgumentsError"

    # Rewind S1-01 cleanly via cos profile -> archives dirty attempt, resets linked worktree, injects Negative Memory
    is_err, rw_res = _call_tool(
        cos_srv,
        "cns_rewind_card",
        {
            "card_id": "S1-01",
            "reason": "Loop on VALUE=999",
            "failure_category": "retry_loop",
            "expected_claim_epoch": 1,
            "verify_log_path": "verify-S1-01.log",
        },
    )
    assert is_err is False, rw_res
    assert rw_res["status"] == "todo"
    assert rw_res["rewound_from_epoch"] == 1
    assert rw_res["claim_epoch"] == 2
    assert rw_res["archived"] is True
    assert rw_res["reset"] is True
    assert rw_res["negative_memory_updated"] is True
    assert (spawned_wt / "app" / "core.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    assert "INVALIDATED_BY_REWIND" in vlog.read_text(encoding="utf-8")

    # Archive file exists at 0o600
    archive_json = repo / ".cns-local" / "attempts" / "EPIC_001_V15" / "S1-01" / "epoch_1.json"
    assert archive_json.is_file()
    if os.name != "nt":
        assert (archive_json.stat().st_mode & 0o777) == 0o600

    # cns_card_read include_brief=True surfaces sanitized attempt_history (no raw patch or secret)
    is_err, brief_res = _call_tool(ro_srv, "cns_card_read", {"card_id": "S1-01", "include_brief": True})
    assert is_err is False, brief_res
    assert "attempt_history" in brief_res
    assert len(brief_res["attempt_history"]) == 1
    assert brief_res["attempt_history"][0]["failure_category"] == "retry_loop"
    assert "patch_text" not in brief_res["attempt_history"][0]
    assert "sk-secret1234567890abcdefghij" not in json.dumps(brief_res["attempt_history"])

    # 3. Close S1-02 bound to clean merged wt_ide and verify cns_worktree_gc dry_run=True default + confirm=True
    (wt_ide / "app" / "extra.py").write_text("VALUE = 200\n", encoding="utf-8")
    _git(wt_ide, "add", "app/extra.py")
    _git(wt_ide, "commit", "-m", "implement s1-02")
    _git(repo, "merge", "--squash", "antigravity/s1-02")
    _git(repo, "commit", "-m", "squash merge s1-02")

    is_err, st_squash = _call_tool(ro_srv, "cns_worktree_status", {"worktree": str(wt_ide)})
    assert is_err is False
    assert st_squash["merge_verified"] is True
    assert st_squash["merge"]["method"] == "tree_equivalent"

    # Bind and close S1-02
    epic_mod.claim_card(ep, "S1-02", agent="worker-2", worktree=str(wt_ide), branch="antigravity/s1-02")
    epic_mod.release_card(ep, "S1-02", status="done", agent="worker-2", accept_worktree="squash merged")

    # Default cns_worktree_gc is dry_run=True (does NOT remove wt_ide)
    is_err, gc_dry = _call_tool(cos_srv, "cns_worktree_gc", {})
    assert is_err is False
    assert gc_dry["dry_run"] is True
    assert any(Path(e["path"]) == wt_ide.resolve() for e in gc_dry["eligible"])
    assert gc_dry["removed"] == []
    assert wt_ide.is_dir()

    # cns_worktree_gc with confirm=True removes clean merged closed-card wt_ide
    is_err, gc_live = _call_tool(cos_srv, "cns_worktree_gc", {"confirm": True})
    assert is_err is False
    assert gc_live["dry_run"] is False
    assert any(Path(e["path"]) == wt_ide.resolve() for e in gc_live["removed"])
    assert not wt_ide.exists()


# ---------------------------------------------------------------------------
# 3. cns://finops privacy filtering + cns_check_pr_proof require_signed_commits
# ---------------------------------------------------------------------------


def test_finops_resource_privacy_and_pr_proof_signed_commits(tmp_path: Path) -> None:
    repo, ep = _create_repo(tmp_path, name="finops_priv_repo")

    # Create a private stream epic under .eos-local/streams/EPIC_999_PRV
    priv_dir = repo / ".eos-local" / "streams" / "EPIC_999_PRV"
    epic_mod.init_epic(priv_dir, "EPIC_999_PRV", "Secret Private Stream", light=False, scope="Private scope")
    priv_ep = epic_mod.load_epic(priv_dir)
    epic_mod.new_card(priv_ep, "S1-01", "Top Secret Model Benchmark", "S1", scope="Private work")
    epic_mod.claim_card(priv_ep, "S1-01", agent="alice")
    epic_mod.release_card(priv_ep, "S1-01", status="done", agent="alice")

    # Configure private stream in cns_local_streams.yaml
    local_streams_cfg = repo / "cns" / "cns_local_streams.yaml"
    local_streams_cfg.write_text(
        "streams:\n  secret_stream:\n    path: .eos-local/streams/EPIC_999_PRV\n    private: true\n",
        encoding="utf-8",
    )

    cns_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_001_V15/S1-01",
        tokens=1000,
        cost_usd=0.12,
        tool="claude",
        model="claude-sonnet-4-5",
        attempt_outcome="verified_done",
    )
    cns_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_999_PRV/S1-01",
        tokens=5000,
        cost_usd=2.50,
        tool="codex",
        model="gpt-5",
        attempt_outcome="verified_done",
    )
    epic_mod.claim_card(ep, "S1-01", agent="alice")
    epic_mod.release_card(ep, "S1-01", status="done", agent="alice")

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos")

    # resources/list reports 8 resources including cns://finops
    res_list = ro_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})["result"]["resources"]
    assert len(res_list) == 8
    assert any(r["uri"] == "cns://finops" for r in res_list)

    # Reading cns://finops with default exclude_private redacts private stream data & strips .eos-local/ paths
    res_resp = ro_srv.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": "cns://finops"}}
    )["result"]
    fin_payload = json.loads(res_resp["contents"][0]["text"])
    dumped = json.dumps(fin_payload)
    assert ".eos-local" not in dumped and ".cns-local" not in dumped
    assert "EPIC_999_PRV" not in dumped
    assert fin_payload["summary"]["redacted_private_events"] >= 1

    # Share card via cns_finops_leaderboard forces public sanitization
    is_err, lb_share = _call_tool(
        cos_srv,
        "cns_finops_leaderboard",
        {"share_card": True, "anonymize": True, "exclude_private": False},
    )
    assert is_err is False
    assert "share_card_markdown" in lb_share
    assert "finops_priv_repo" not in lb_share["share_card_markdown"]
    assert "EPIC_999_PRV" not in lb_share["share_card_markdown"]

    # cns_check_pr_proof passes require_signed_commits=True and fails on unsigned commit
    (repo / "app" / "core.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(repo, "add", "app/core.py")
    _git(repo, "commit", "-m", "unsigned change")
    is_err, proof_res = _call_tool(
        ro_srv,
        "cns_check_pr_proof",
        {
            "epic": "EPIC_001_V15",
            "cards": ["S1-01"],
            "base": "HEAD~1",
            "head": "HEAD",
            "require_signed_commits": True,
            "strict": True,
        },
    )
    assert is_err is False
    assert proof_res["require_signed_commits"] is True
    assert proof_res["signed_commits"]["ok"] is False
    assert proof_res["passed"] is False


# ---------------------------------------------------------------------------
# 4. Doctor DOC-08 upgrade (squash-merge, split-brain _eos/, closed-card GC)
# ---------------------------------------------------------------------------


def test_doctor_doc08_squash_merge_split_brain_and_closed_card_gc(tmp_path: Path) -> None:
    repo, ep = _create_repo(tmp_path, name="doc08_v150_repo")
    wt_dir = tmp_path / "doc08_v150_repo-wt-s1-01"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_001_V15/S1-01", str(wt_dir), "HEAD")

    # Commit in linked worktree, then squash-merge into main
    (wt_dir / "app" / "core.py").write_text("VALUE = 42\n", encoding="utf-8")
    _git(wt_dir, "add", "app/core.py")
    _git(wt_dir, "commit", "-m", "feat S1-01")
    _git(repo, "merge", "--squash", "eos/EPIC_001_V15/S1-01")
    _git(repo, "commit", "-m", "squash merge S1-01")

    # 1. Squash-merged clean branch with NO closed card bound -> ZERO DOC-08 warnings!
    rep_squash = cns_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    assert not any(f["code"] == "DOC-08" for f in rep_squash["findings"]), rep_squash["findings"]

    # 2. Dirty _cns/ inside linked worktree -> DOC-08 split_brain_eos_diff warning!
    (wt_dir / "specs" / "EPIC_001_V15" / "_cns" / "rogue.md").write_text("dirty\n", encoding="utf-8")
    rep_sb = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    sb_findings = [
        f for f in rep_sb["findings"] if f["code"] == "DOC-08" and f["category"] == "split_brain_eos_diff"
    ]
    assert len(sb_findings) == 1
    assert sb_findings[0]["severity"] == "warning"
    (wt_dir / "specs" / "EPIC_001_V15" / "_cns" / "rogue.md").unlink()

    # 3. Closed card bound to clean merged linked worktree -> DOC-08 recommends `worktree gc --dry-run`
    epic_mod.claim_card(ep, "S1-01", agent="worker-1", worktree=str(wt_dir), branch="eos/EPIC_001_V15/S1-01")
    epic_mod.release_card(ep, "S1-01", status="done", agent="worker-1", accept_worktree="squash merged")

    rep_closed = cns_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    closed_findings = [
        f for f in rep_closed["findings"] if f["code"] == "DOC-08" and f["category"] == "stale_closed_worktrees"
    ]
    assert len(closed_findings) == 1
    assert "worktree gc --dry-run" in closed_findings[0]["recommendation"]


# ---------------------------------------------------------------------------
# 5. Doctor DOC-15 FinOps hygiene & CLI JSON output
# ---------------------------------------------------------------------------


def test_doctor_doc15_tracked_permissions_fix_and_pricing_staleness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ = _create_repo(tmp_path, name="doc15_v150_repo")
    (repo / "AGENTS.md").write_text(
        f"# Rules\nRead eos/CNS_AGENT_RULES.md (EOS v{cns_doctor.CNS_VERSION}).\n",
        encoding="utf-8",
    )
    _git(repo, "add", "AGENTS.md")
    _git(repo, "commit", "-m", "add AGENTS.md")

    # 1. Fresh default repo (< 90d) -> zero DOC-15 findings & strict clean exit 0
    rep_fresh = cns_doctor.run_doctor(repo, include_global=False, check_epics=True, epic_mod=epic_mod)
    assert not any(f["code"] == "DOC-15" for f in rep_fresh["findings"]), rep_fresh["findings"]
    assert "DOC-08" in rep_fresh["checks_executed"]
    assert "DOC-15" in rep_fresh["checks_executed"]

    # 2. Loose 0o644 permissions on .eos-local/finops_rollup.json -> WARN, and fix=True -> 0o600
    rollup_path = cns_finops.finops_rollup_path(repo)
    rollup_path.parent.mkdir(parents=True, exist_ok=True)
    rollup_path.write_text("{}\n", encoding="utf-8")
    if os.name != "nt":
        os.chmod(rollup_path, 0o644)
        rep_perm = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
        perm_warns = [
            f for f in rep_perm["findings"] if f["code"] == "DOC-15" and f["category"] == "finops_permissions"
        ]
        assert len(perm_warns) == 1
        assert perm_warns[0]["severity"] == "warning"

        rep_fixed = cns_doctor.run_doctor(repo, include_global=False, check_epics=False, fix=True)
        assert not any(
            f["code"] == "DOC-15" and f["category"] == "finops_permissions" for f in rep_fixed["findings"]
        )
        assert (stat.S_IMODE(rollup_path.stat().st_mode)) == 0o600

    # 3. Git-tracked FinOps file -> DOC-15 ERROR
    rel_rollup = rollup_path.relative_to(repo).as_posix()
    _git(repo, "add", "-f", rel_rollup)
    _git(repo, "commit", "-m", "accidentally track finops_rollup")
    rep_tracked = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    tracked_errs = [
        f for f in rep_tracked["findings"] if f["code"] == "DOC-15" and f["category"] == "finops_local_tracked"
    ]
    assert len(tracked_errs) == 1
    assert tracked_errs[0]["severity"] == "error"
    assert rep_tracked["ok"] is False
    _git(repo, "rm", "--cached", rel_rollup)
    _git(repo, "commit", "-m", "untrack finops_rollup")

    # 4. Stale (>90d) DEFAULT_PRICING_FALLBACK -> DOC-15 WARN
    old_epoch = time.time()
    monkeypatch.setattr(
        cns_finops,
        "DEFAULT_PRICING_FALLBACK",
        {**cns_finops.DEFAULT_PRICING_FALLBACK, "effective_date": "2020-01-01", "stale_after_days": 90},
    )
    assert cns_finops.check_pricing_staleness(repo_root=repo, now_epoch=old_epoch)["is_stale"] is True
    rep_stale = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    stale_warns = [
        f for f in rep_stale["findings"] if f["code"] == "DOC-15" and f["category"] == "finops_pricing_stale"
    ]
    assert len(stale_warns) == 1
    assert stale_warns[0]["severity"] == "warning"
    assert ".cns-local/pricing.json" in stale_warns[0]["recommendation"]

    # 5. CLI `epic.py doctor --no-global --json` includes DOC-08 and DOC-15 cleanly
    env = dict(os.environ)
    yaml_site = str(Path(yaml.__file__).resolve().parent.parent)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{yaml_site}{os.pathsep}{existing_pp}" if existing_pp else yaml_site
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "doctor", "--repo", str(repo), "--no-global", "--json"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    cli_rep = json.loads(proc.stdout)
    assert "DOC-08" in cli_rep["checks_executed"]
    assert "DOC-15" in cli_rep["checks_executed"]


def test_mcp_worktree_gc_skipped_and_status_private_redaction(tmp_path: Path) -> None:
    repo, _ep = _create_repo(tmp_path, name="mcp_priv_wt_repo", multi_user=True)

    # Create a private stream epic under .eos-local/streams/EPIC_999_PRV
    priv_dir = repo / ".eos-local" / "streams" / "EPIC_999_PRV"
    epic_mod.init_epic(priv_dir, "EPIC_999_PRV", "Secret Private Stream", light=False, scope="Private scope")
    priv_ep = epic_mod.load_epic(priv_dir)
    epic_mod.new_card(priv_ep, "S1-99", "Confidential private task", "S1", scope="Private work")
    (repo / "cns" / "cns_local_streams.yaml").write_text(
        "streams:\n  secret_stream:\n    path: .eos-local/streams/EPIC_999_PRV\n    private: true\n",
        encoding="utf-8",
    )

    # Spawn a clean linked worktree bound by branch name (active in_progress card -> skipped in GC)
    wt_prv = tmp_path / "mcp_priv_wt_repo-wt-s1-99"
    _git(repo, "worktree", "add", "-b", "eos/EPIC_999_PRV/S1-99", str(wt_prv), "HEAD")
    epic_mod.claim_card(
        priv_ep,
        "S1-99",
        agent="alice",
        branch="eos/EPIC_999_PRV/S1-99",
        accept_remote_card=True,
    )

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly", agent="ro-agent")
    cos_srv = cns_mcp.EosMcpServer(repo, profile="cos", agent="alice")

    # 1. cns_worktree_gc in multi_user mode must redact private active_card UID & path in skipped
    is_err, gc_res = _call_tool(cos_srv, "cns_worktree_gc", {"confirm": False})
    assert is_err is False, gc_res
    skipped_json = json.dumps(gc_res["skipped"])
    assert "EPIC_999_PRV" not in skipped_json
    assert "S1-99" not in skipped_json
    assert str(wt_prv.resolve()) not in skipped_json
    redacted_skips = [
        s for s in gc_res["skipped"] if str(s.get("reason") or "").startswith("active_card:[redacted]")
    ]
    assert len(redacted_skips) == 1
    assert redacted_skips[0]["path"] == "[redacted]"

    # 2. cns_worktree_status(worktree=...) WITHOUT card_id= redacts branch, bound_card, and dirty_eos_files
    #    and keeps decision synchronized with merge_verified
    dirty_priv = wt_prv / ".eos-local" / "streams" / "EPIC_999_PRV" / "_eos" / "work" / "S1-99.md"
    dirty_priv.parent.mkdir(parents=True, exist_ok=True)
    dirty_priv.write_text("secret split-brain\n", encoding="utf-8")

    is_err, st_res = _call_tool(ro_srv, "cns_worktree_status", {"worktree": str(wt_prv)})
    assert is_err is False, st_res
    assert st_res["branch"] == "[redacted]"
    assert st_res["bound_card"]["uid"] == "[redacted]"
    assert st_res["bound_card"]["epic"] == "[redacted]"
    assert st_res["bound_card"]["card_id"] == "[redacted]"
    assert st_res["bound_card"]["is_private"] is True
    st_json = json.dumps(st_res)
    assert "EPIC_999_PRV" not in st_json
    assert "S1-99" not in st_json
    assert st_res["decision"] == cns_worktree.evaluate_worktree_release_gate(
        True,
        bool(st_res["exists"]),
        bool(st_res["is_dirty"]),
        bool(st_res["merge_verified"]),
        False,
    )
