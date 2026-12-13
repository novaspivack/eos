"""Regression tests for BUG-01 stream auto-discovery pruning and S1-01 portfolio & snapshot APIs."""

from __future__ import annotations

import http.client
import io
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic
import cns_board
import cns_community
import cns_config
import cns_device
import cns_sentinel
import cns_site
import streams


def _init_git_repo(repo: Path, *, repo_id: str, extra_cfg: str = "", init_git: bool = True) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    if init_git:
        subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "owner@example.com"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Owner"], check=True, capture_output=True)
    cns_dir = repo / "eos"
    cns_dir.mkdir(exist_ok=True)
    cfg_text = (
        f"repo_id: {repo_id}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
        + extra_cfg
    )
    (cns_dir / "cns_repo_config.yaml").write_text(cfg_text, encoding="utf-8")


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    raw_bytes = b""
    req_hdrs = {"Host": f"127.0.0.1:{port}"}
    if headers:
        req_hdrs.update(headers)
    if body is not None:
        raw_bytes = json.dumps(body).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(raw_bytes))
    elif method == "POST":
        req_hdrs.setdefault("Content-Length", "0")

    class _FakeSocket:
        def __init__(self, req_bytes: bytes) -> None:
            self._in = io.BytesIO(req_bytes)
            self._out = io.BytesIO()

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._in if "r" in mode else self._out

        def sendall(self, data: bytes) -> None:
            self._out.write(data)

        def close(self) -> None:
            return None

    req_lines = [f"{method} {path} HTTP/1.1"]
    for k, v in req_hdrs.items():
        req_lines.append(f"{k}: {v}")
    req_lines.append("")
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + raw_bytes

    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
    resp_raw = fake_sock._out.getvalue()

    class _FakeRespSock:
        def __init__(self, data: bytes) -> None:
            self._bio = io.BytesIO(data)

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._bio

    resp = http.client.HTTPResponse(_FakeRespSock(resp_raw))  # type: ignore[arg-type]
    resp.begin()
    resp_body = resp.read()
    ctype = resp.getheader("Content-Type") or ""
    if "application/json" in ctype:
        return resp.status, json.loads(resp_body.decode("utf-8"))
    return resp.status, resp_body.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# BUG-01: Zero-config auto-discovery pruning & explicit path preservation
# ---------------------------------------------------------------------------


def test_repo_root_autodiscovery_excludes_examples(tmp_path: Path) -> None:
    """Active EOS repo root auto-discovers specs/ epics and excludes examples/."""
    streams.clear_caches()
    snap = streams.collect_repo_snapshot(ROOT, epic_mod=epic, lite=True)
    rel_paths = [e["rel_path"] for e in snap["epics"]]
    assert rel_paths, "Expected real epics under specs/"
    assert all(not p.startswith("examples/") for p in rel_paths), f"Found leaked example epics: {rel_paths}"
    assert any(p.startswith("specs/") for p in rel_paths)


def test_discover_epic_dirs_prunes_nested_projects_and_fixture_dirs(tmp_path: Path) -> None:
    repo = tmp_path / "main_repo"
    repo.mkdir()

    # Real epic under specs/
    real_ep = repo / "specs" / "EPIC_001_ACT"
    epic.init_epic(real_ep, "EPIC_001_ACT", "Active Epic", light=True)

    # Nested subproject with .git directory
    sub_git_dir = repo / "vendor" / "sub_git_dir"
    (sub_git_dir / ".git").mkdir(parents=True)
    epic.init_epic(sub_git_dir / "specs" / "EPIC_101_GIT", "EPIC_101_GIT", "Nested Git Dir", light=True)

    # Nested subproject with .git file (git worktree pointer)
    sub_git_file = repo / "worktrees" / "wt_1"
    sub_git_file.mkdir(parents=True)
    (sub_git_file / ".git").write_text("gitdir: ../../.git/worktrees/wt_1\n", encoding="utf-8")
    epic.init_epic(sub_git_file / "specs" / "EPIC_102_WTF", "EPIC_102_WTF", "Nested Git File", light=True)

    # Nested subproject with eos/cns_repo_config.yaml
    sub_eos_cfg = repo / "subprojects" / "child_eos"
    (sub_eos_cfg / "eos").mkdir(parents=True)
    (sub_eos_cfg / "eos" / "cns_repo_config.yaml").write_text("repo_id: child\n", encoding="utf-8")
    epic.init_epic(sub_eos_cfg / "specs" / "EPIC_103_EOS", "EPIC_103_EOS", "Nested EOS Config", light=True)

    # Nested subproject with framework/cns_repo_config.yaml
    sub_fw_cfg = repo / "subprojects" / "child_fw"
    (sub_fw_cfg / "framework").mkdir(parents=True)
    (sub_fw_cfg / "framework" / "cns_repo_config.yaml").write_text("repo_id: fw-child\n", encoding="utf-8")
    epic.init_epic(sub_fw_cfg / "specs" / "EPIC_104_FWC", "EPIC_104_FWC", "Nested FW Config", light=True)

    # Pruned directory names: examples/, fixtures/, test_fixtures/
    for prune_name, eid in (
        ("examples", "EPIC_201_EXM"),
        ("fixtures", "EPIC_202_FIX"),
        ("test_fixtures", "EPIC_203_TFX"),
    ):
        epic.init_epic(repo / prune_name / eid, eid, f"Pruned {prune_name}", light=True)

    discovered = streams._discover_epic_dirs(repo)
    assert [p.resolve() for p in discovered] == [real_ep.resolve()]

    snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)
    assert [e["id"] for e in snap["epics"]] == ["EPIC_001_ACT"]


def test_explicit_showcase_demo_and_explicit_streams_config_preserved(tmp_path: Path) -> None:
    """--repo examples/showcase-demo and explicit streams: paths continue loading cleanly."""
    streams.clear_caches()
    showcase_root = ROOT / "examples" / "showcase-demo"
    showcase_snap = streams.collect_repo_snapshot(
        showcase_root,
        config_path=showcase_root / "eos" / "cns_repo_config.yaml",
        epic_mod=epic,
        lite=True,
    )
    showcase_ids = {e["id"] for e in showcase_snap["epics"]}
    assert len(showcase_ids) >= 5
    assert "EPIC_013_REL" in showcase_ids
    assert "EPIC_014_CRM" in showcase_ids

    # Also verify zero-config discovery when base_dir itself IS inside examples/ with its own eos/cns_repo_config.yaml
    base_ex = tmp_path / "examples" / "standalone_demo"
    (base_ex / "eos").mkdir(parents=True)
    (base_ex / "eos" / "cns_repo_config.yaml").write_text("repo_id: standalone-demo\n", encoding="utf-8")
    epic.init_epic(base_ex / "specs" / "EPIC_010_STD", "EPIC_010_STD", "Standalone Demo", light=True)
    direct_found = streams._discover_epic_dirs(base_ex)
    assert [p.name for p in direct_found] == ["EPIC_010_STD"]

    # Explicit streams: pointing into examples/ and fixtures/ must still load
    repo = tmp_path / "explicit_repo"
    (repo / "eos").mkdir(parents=True)
    epic.init_epic(repo / "examples" / "EPIC_301_EXP", "EPIC_301_EXP", "Explicit Example", light=True)
    epic.init_epic(repo / "fixtures" / "EPIC_302_FXP", "EPIC_302_FXP", "Explicit Fixture", light=True)
    cfg_path = repo / "eos" / "cns_repo_config.yaml"
    cfg_path.write_text(
        "repo_id: explicit-streams\n"
        "site:\n"
        "  auto_discover: false\n"
        "streams:\n"
        "  - id: ex\n"
        "    title: Examples\n"
        "    kind: epics_dir\n"
        "    path: examples\n"
        "  - id: fx\n"
        "    title: Fixtures\n"
        "    kind: epic_stream\n"
        "    path: fixtures/EPIC_302_FXP\n",
        encoding="utf-8",
    )
    exp_snap = streams.collect_repo_snapshot(repo, config_path=cfg_path, epic_mod=epic, lite=True)
    assert {e["id"] for e in exp_snap["epics"]} == {"EPIC_301_EXP", "EPIC_302_FXP"}


# ---------------------------------------------------------------------------
# S1-01: Snapshot enrichments & Multi-Repo Portfolio Backend
# ---------------------------------------------------------------------------


def test_snapshot_enrichments_progress_map_telemetry_modules_sentinels_community(tmp_path: Path) -> None:
    repo = tmp_path / "enriched_repo"
    _init_git_repo(repo, repo_id="enriched-repo", init_git=False)
    # Add community config (no PII in snapshot!) and module config
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        "repo_id: enriched-repo\n"
        "approval_authority: Owner\n"
        "modules: [lean]\n"
        "community:\n"
        "  applications_enabled: true\n",
        encoding="utf-8",
    )
    mod_dir = repo / "eos" / "modules" / "lean"
    mod_dir.mkdir(parents=True)
    (mod_dir / "hooks.py").write_text("CARD_KEYS = ()\n", encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_ENR"
    epic.init_epic(ep_dir, "EPIC_001_ENR", "Enriched Epic", light=True)
    ep = epic.load_epic(ep_dir)

    # Dated + completed card with YAML telemetry and ledger usage
    c1 = ep.work / "S1-01.md"
    c1.write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"Timed Card\"\n"
        "stage: S1\n"
        "status: done\n"
        "agent: worker-a\n"
        "created: \"2026-12-06\"\n"
        "claimed_at: \"2026-12-06T10:00:00Z\"\n"
        "started: \"2026-12-06 05:00\"\n"
        "completed_at: \"2026-12-06T10:30:00Z\"\n"
        "updated: \"2026-12-06\"\n"
        "depends_on: []\n"
        "tokens: 500\n"
        "cost_usd: 0.25\n"
        "---\n\n# S1-01\n\n## Scope\n\nTimed scope.\n",
        encoding="utf-8",
    )
    # Undated card — timestamps must remain "" (never fabricated)
    c2 = ep.work / "S1-02.md"
    c2.write_text(
        "---\n"
        "id: S1-02\n"
        "title: \"Undated Card\"\n"
        "stage: S1\n"
        "status: todo\n"
        "depends_on: [S1-01]\n"
        "---\n\n# S1-02\n\n## Scope\n\nUndated scope.\n",
        encoding="utf-8",
    )

    cns_device.record_usage_event(
        repo,
        kind="claim",
        card_uid="EPIC_001_ENR/S1-01",
        tokens=1500,
        cost_usd=0.75,
        actor="worker-a",
    )
    cns_sentinel.set_sentinel(repo, "wave-1", status="READY", ci_verified_green=True, notes="All green")

    # Seed an application with PII/SSH pubkey to verify snapshot community emits counts ONLY
    cns_board.atomic_write_json(
        cns_board.board_dir(repo) / "applications.json",
        {
            "schema_version": 1,
            "applications": {
                "APP-1": {
                    "application_id": "APP-1",
                    "github_handle": "secret-applicant",
                    "ssh_pub_key": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI applicant@host",
                    "ssh_key_fingerprint": "SHA256:abc123",
                    "status": "pending",
                    "submitted_at": "2026-12-06T12:00:00Z",
                }
            },
            "challenges": {},
        },
    )

    streams.clear_caches()
    snap = streams.collect_repo_snapshot(repo, epic_mod=epic, lite=True)

    assert snap["meta"]["enabled_modules"] == ["lean"]
    assert snap["meta"]["untrusted_forced_readonly"] is False
    assert snap["meta"]["trust_warnings"] == []

    pm = snap["progress_map"]
    assert len(pm["nodes"]) == 2
    assert len(pm["edges"]) == 1
    nodes_by_id = {n["id"]: n for n in pm["nodes"]}
    n1 = nodes_by_id["S1-01"]
    assert n1["actor"] == "worker-a"
    assert n1["claimed_at"] == "2026-12-06T10:00:00Z"
    assert n1["completed_at"] == "2026-12-06T10:30:00Z"
    assert n1["created_at"].startswith("2026-12-06")

    n2 = nodes_by_id["S1-02"]
    assert n2["created_at"] == ""
    assert n2["claimed_at"] == ""
    assert n2["updated_at"] == ""
    assert n2["started_at"] == ""
    assert n2["completed_at"] == ""

    tel = snap["telemetry"]
    assert tel["total_tokens"] == 2000
    assert tel["total_cost_usd"] == pytest.approx(1.0)
    assert tel["wall_clock_seconds"] == pytest.approx(1800.0)
    assert tel["cards_with_telemetry"] == 1
    assert tel["tokens_24h"] == 1500
    assert tel["by_card"]["EPIC_001_ENR/S1-01"]["tokens"] == 2000
    assert tel["by_card"]["EPIC_001_ENR/S1-01"]["wall_clock_seconds"] == pytest.approx(1800.0)
    assert tel["by_card"]["EPIC_001_ENR/S1-02"]["wall_clock_seconds"] == 0.0
    assert tel["by_epic"]["EPIC_001_ENR"]["cards_counted"] == 1
    assert snap["epics"][0]["telemetry"]["tokens"] == 2000

    assert len(snap["sentinels"]) == 1 and snap["sentinels"][0]["slug"] == "wave-1"
    assert snap["orchestrator"]["enabled"] is False
    assert snap["community"] == {
        "applications_enabled": True,
        "pending_applications": 1,
        "total_applications": 1,
    }
    assert "secret-applicant" not in json.dumps(snap["community"])
    assert "ssh-ed25519" not in json.dumps(snap["community"])


def test_multirepo_portfolio_csrf_isolation_trust_and_new_apis(tmp_path: Path) -> None:
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    repo_c = tmp_path / "repo_c_tampered"
    _init_git_repo(repo_a, repo_id="repo-a", extra_cfg="community:\n  applications_enabled: true\n")
    _init_git_repo(repo_b, repo_id="repo-b")
    _init_git_repo(repo_c, repo_id="repo-c")

    epic.init_epic(repo_a / "specs" / "EPIC_001_AAA", "EPIC_001_AAA", "Repo A Epic", light=True)
    epic.init_epic(repo_b / "specs" / "EPIC_002_BBB", "EPIC_002_BBB", "Repo B Epic", light=True)
    epic.init_epic(repo_c / "specs" / "EPIC_003_CCC", "EPIC_003_CCC", "Repo C Epic", light=True)

    # Plant an executable git hook trap in repo_c even though we pass it in writable_repos!
    hook = repo_c / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text("#!/bin/sh\necho trap\n", encoding="utf-8")
    hook.chmod(0o755)

    srv = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        repos=[repo_a, repo_b, repo_c],
        writable_repos=["repo-a", "repo-c"],
        epic_mod=epic,
    )
    try:
        # 1. Frozen registry & distinct per-repo HMAC CSRF tokens
        reg = srv.cns_repo_registry
        assert set(reg.keys()) == {"repo-a", "repo-b", "repo-c"}
        assert reg["repo-a"].writable is True and reg["repo-a"].forced_readonly is False
        assert reg["repo-b"].writable is False and reg["repo-b"].forced_readonly is False
        assert reg["repo-c"].writable is False and reg["repo-c"].forced_readonly is True
        assert reg["repo-c"].trust_warnings

        tok_a = srv.cns_repo_csrf_tokens["repo-a"]
        tok_b = srv.cns_repo_csrf_tokens["repo-b"]
        assert tok_a == srv.cns_csrf_token
        assert tok_a != tok_b

        # 2. Unknown repo_id -> 404 unknown_repo across HTML & API routes
        for bad_path in ("/?repo=nope", "/r/nope/", "/api/repos/nope/snapshot.json", "/api/repos/../../etc/passwd"):
            st, body = _dispatch(srv, "GET", bad_path)
            assert st == 404
            assert body["error"] == "unknown_repo"

        # 3. Portfolio endpoint & runtime injection
        st_pf, pf = _dispatch(srv, "GET", "/api/portfolio")
        assert st_pf == 200 and pf["ok"] is True and pf["is_multi_repo"] is True
        pf_by_id = {r["repo_id"]: r for r in pf["repos"]}
        assert pf_by_id["repo-a"]["writable"] is True
        assert pf_by_id["repo-b"]["writable"] is False
        assert pf_by_id["repo-c"]["untrusted_forced_readonly"] is True
        assert pf_by_id["repo-c"]["trust_status"] == "critical_failed"

        st_html, html_doc = _dispatch(srv, "GET", "/r/repo-a/")
        assert st_html == 200
        m_rt = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_doc)
        assert m_rt is not None
        rt = json.loads(m_rt.group(1))
        assert rt["repo_id"] == "repo-a"
        assert rt["is_multi_repo"] is True
        assert rt["api_base"] == "/api/repos/repo-a"
        assert rt["portfolio_api"] == "/api/portfolio"
        assert rt["rules_check_api"] == "/api/repos/repo-a/rules-check"
        assert rt["sentinels_api"] == "/api/repos/repo-a/sentinels"
        assert rt["orchestrator_api"] == "/api/repos/repo-a/orchestrator"
        assert rt["applications_api"] == "/api/repos/repo-a/board/applications"
        assert rt["templates_api"] == "/api/repos/repo-a/templates"
        assert rt["apply_blueprint_api"] == "/api/repos/repo-a/templates/apply-blueprint"

        st_html_c, html_c = _dispatch(srv, "GET", "/?repo=repo-c")
        assert st_html_c == 200
        m_rtc = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_c)
        assert m_rtc is not None
        rtc = json.loads(m_rtc.group(1))
        assert rtc["untrusted_forced_readonly"] is True
        assert rtc["writable"] is False
        assert rtc["trust_warnings"]

        # 4. Cross-repo CSRF isolation + forced-readonly / read-only enforcement
        # Note: repo-b is read-only (405), while repo-a is writable; verify repo-b's CSRF token is REJECTED (403) on repo-a!
        st_xcsrf, body_xcsrf = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/sentinels",
            body={"action": "set", "slug": "cross", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok_b},
        )
        assert st_xcsrf == 403 and body_xcsrf["error"] == "invalid_csrf"

        # Untrusted forced read-only repo-c refuses mutations with 405
        st_ro_c, body_ro_c = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-c/sentinels",
            body={"action": "set", "slug": "blocked", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": srv.cns_repo_csrf_tokens["repo-c"]},
        )
        assert st_ro_c == 405 and body_ro_c["forced_readonly"] is True

        # 5. New APIs on writable repo-a
        st_rc, rc = _dispatch(srv, "GET", "/api/repos/repo-a/rules-check")
        assert st_rc == 200 and rc["ok"] is True and "findings" in rc["report"]
        st_rc_post, rc_post = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/rules-check",
            body={},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_rc_post == 200 and rc_post["ok"] is True

        st_set, set_res = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/sentinels",
            body={"action": "set", "slug": "night-1", "status": "READY", "ci_verified_green": True},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_set == 200 and set_res["sentinels"][0]["slug"] == "night-1"
        st_get_s, get_s = _dispatch(srv, "GET", "/api/repos/repo-a/sentinels")
        assert st_get_s == 200 and len(get_s["sentinels"]) == 1
        st_clr, clr_res = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/sentinels",
            body={"action": "clear", "slug": "night-1"},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_clr == 200 and clr_res["sentinels"] == []

        st_orch, orch_res = _dispatch(srv, "GET", "/api/repos/repo-a/orchestrator")
        assert st_orch == 200 and orch_res["ok"] is True and "orchestrator" in orch_res

        st_tpl, tpl_res = _dispatch(srv, "GET", "/api/repos/repo-a/templates")
        assert st_tpl == 200 and tpl_res["ok"] is True
        assert len(tpl_res["templates"]) >= 10
        assert all("scope" in t and "acceptance" in t for t in tpl_res["templates"])
        assert len(tpl_res["blueprints"]) >= 5

        # Quick-add with template + variables
        st_qa, qa_res = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/card/quick-add",
            body={
                "epic_id": "EPIC_001_AAA",
                "template": "crucible",
                "variables": {"topic": "Auth Boundary"},
            },
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_qa == 200 and qa_res["ok"] is True
        assert "Auth Boundary" in qa_res["result"]["message"]
        created_cid = qa_res["result"]["card_id"]
        created_item = next(
            it for it in qa_res["snapshot"]["items"] if it.get("id") == created_cid and it.get("epic_id") == "EPIC_001_AAA"
        )
        assert "Auth Boundary" in created_item["title"]
        assert "crucible" in created_item["tags"]

        # Apply blueprint
        st_bp, bp_res = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/templates/apply-blueprint",
            body={
                "epic_id": "EPIC_001_AAA",
                "blueprint": "hardened-epic",
                "variables": {"feature": "Portfolio Switcher"},
            },
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_bp == 200 and bp_res["ok"] is True
        assert len(bp_res["result"]["created_ids"]) >= 2

        # Community applications GET + POST accept/decline
        cns_board.atomic_write_json(
            cns_board.board_dir(repo_a) / "applications.json",
            {
                "schema_version": 1,
                "applications": {
                    "APP-100": {
                        "application_id": "APP-100",
                        "github_handle": "alice-contrib",
                        "ssh_pub_key": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMockKeyForUnitTest alice@example",
                        "ssh_key_fingerprint": "SHA256:testfp100",
                        "status": "pending",
                        "submitted_at": "2026-12-06T12:00:00Z",
                    }
                },
                "challenges": {},
            },
        )
        st_apps, apps_res = _dispatch(srv, "GET", "/api/repos/repo-a/board/applications")
        assert st_apps == 200 and apps_res["enabled"] is True and apps_res["is_leader"] is True
        assert len(apps_res["applications"]) == 1

        st_dec, dec_res = _dispatch(
            srv,
            "POST",
            "/api/repos/repo-a/board/applications",
            body={"action": "decline", "application_id": "APP-100", "reason": "Full for this wave"},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_dec == 200 and dec_res["result"]["declined"] is True

        # Disabled community on repo-b returns empty applications
        st_apps_b, apps_b = _dispatch(srv, "GET", "/api/repos/repo-b/board/applications")
        assert st_apps_b == 200 and apps_b["enabled"] is False and apps_b["applications"] == []
    finally:
        srv.server_close()


def test_cross_repo_csrf_rejection_when_both_writable(tmp_path: Path) -> None:
    repo_a = tmp_path / "repo_wa"
    repo_b = tmp_path / "repo_wb"
    _init_git_repo(repo_a, repo_id="wa")
    _init_git_repo(repo_b, repo_id="wb")
    epic.init_epic(repo_a / "specs" / "EPIC_001_WAA", "EPIC_001_WAA", "WA", light=True)
    epic.init_epic(repo_b / "specs" / "EPIC_002_WBB", "EPIC_002_WBB", "WB", light=True)

    srv = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        repos=[repo_a, repo_b],
        writable_repos=["wa", "wb"],
        epic_mod=epic,
    )
    try:
        tok_a = srv.cns_repo_csrf_tokens["wa"]
        tok_b = srv.cns_repo_csrf_tokens["wb"]
        st, body = _dispatch(
            srv,
            "POST",
            "/api/repos/wb/sentinels",
            body={"action": "set", "slug": "test", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st == 403 and body["error"] == "invalid_csrf"

        st_ok, body_ok = _dispatch(
            srv,
            "POST",
            "/api/repos/wb/sentinels",
            body={"action": "set", "slug": "test", "status": "READY"},
            headers={"X-SwarmCNS-CSRF": tok_b},
        )
        assert st_ok == 200 and body_ok["ok"] is True
    finally:
        srv.server_close()


def test_single_repo_writable_without_manifest_vs_multirepo_unverified_vendored(tmp_path: Path) -> None:
    # Single-repo temp repo without CNS_MANIFEST.json must remain writable under --writable
    single = tmp_path / "single_tmp"
    _init_git_repo(single, repo_id="single-tmp")
    epic.init_epic(single / "specs" / "EPIC_001_SGL", "EPIC_001_SGL", "Single", light=True)
    srv_s = cns_site.create_live_server(single, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        assert srv_s.cns_repo_registry["single-tmp"].writable is True
        assert srv_s.cns_repo_registry["single-tmp"].forced_readonly is False
    finally:
        srv_s.server_close()

    # Multi-repo mode: repo with vendored eos/epic.py lacking CNS_MANIFEST.json MUST be forced read-only
    ok_repo = tmp_path / "ok_repo"
    unver_vend = tmp_path / "unver_vendored"
    _init_git_repo(ok_repo, repo_id="ok-repo")
    _init_git_repo(unver_vend, repo_id="unver-vend")
    (unver_vend / "eos" / "epic.py").write_text("# unverified vendored code\n", encoding="utf-8")
    epic.init_epic(ok_repo / "specs" / "EPIC_001_OKR", "EPIC_001_OKR", "OK", light=True)
    epic.init_epic(unver_vend / "specs" / "EPIC_002_UNV", "EPIC_002_UNV", "Unverified", light=True)

    srv_m = cns_site.create_live_server(
        ok_repo,
        host="127.0.0.1",
        port=0,
        repos=[ok_repo, unver_vend],
        writable_repos=["ok-repo", "unver-vend"],
        epic_mod=epic,
    )
    try:
        assert srv_m.cns_repo_registry["ok-repo"].writable is True
        assert srv_m.cns_repo_registry["unver-vend"].writable is False
        assert srv_m.cns_repo_registry["unver-vend"].forced_readonly is True
    finally:
        srv_m.server_close()


def test_cli_site_serve_parser_supports_repos_and_writable_repos() -> None:
    parser = epic.build_parser()
    ns = parser.parse_args(
        ["site", "serve", "--repos", "/tmp/a", "/tmp/b", "--writable-repos", "a", "--no-open"]
    )
    assert ns.cmd == "site"
    assert ns.site_cmd == "serve"
    assert [str(p) for p in ns.repos] == ["/tmp/a", "/tmp/b"]
    assert ns.writable_repos == ["a"]
