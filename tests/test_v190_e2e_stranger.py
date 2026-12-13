"""Zero-Tax Non-Autopilot + Full v1.9.0 Stranger Subprocess End-to-End Suite (S3-03).

Every EOS operation in this suite runs strictly via real ``subprocess.run``
invocations of ``framework/epic.py`` and ``plugins/antigravity-swarmcns/hooks/cns_board_poll.py``
in fresh ``git init -b main`` repositories with an isolated ``HOME``.
No internal Python state helpers are imported or called to mutate state.
"""

from __future__ import annotations

import json
import os
import re
import site
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
EPIC_PY = REPO_ROOT / "framework" / "epic.py"
BOARD_POLL_PY = REPO_ROOT / "plugins" / "antigravity-swarmcns" / "hooks" / "cns_board_poll.py"


def _isolated_cli_env(fake_home: Path) -> dict[str, str]:
    fake_home.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["HOME"] = str(fake_home)
    env["CNS_GLOBAL_HOME"] = str(fake_home / ".eos")
    env["PLUGIN_DATA"] = str(fake_home / ".plugin_data")
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for var in (
        "CNS_CONFIG",
        "CNS_MASTER_POLICY_PATH",
        "CNS_TRUSTED_RUNTIME",
        "CNS_PACKAGE_INSTALL",
        "CNS_AGENT_ID",
        "CNS_AGENT",
        "CNS_SESSION_ID",
        "CNS_SESSION_TOOL",
        "CNS_CHAT_TITLE",
        "CNS_MODEL_FAMILY",
        "CNS_GLOBAL_SETTINGS_PATH",
        "CNS_AUTO_HOOK",
        "CNS_ALLOW_INSECURE_AUTOPILOT",
    ):
        env.pop(var, None)

    py_entries: list[str] = []
    for entry in [str(REPO_ROOT / "framework"), *sys.path]:
        if entry and entry not in py_entries:
            py_entries.append(entry)
    try:
        user_site = site.getusersitepackages()
        if isinstance(user_site, str) and user_site and user_site not in py_entries:
            py_entries.append(user_site)
    except Exception:
        pass
    existing_pp = env.get("PYTHONPATH", "")
    if existing_pp:
        for entry in existing_pp.split(os.pathsep):
            if entry and entry not in py_entries:
                py_entries.append(entry)
    env["PYTHONPATH"] = os.pathsep.join(py_entries)
    return env


def _git(repo: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _eos(cwd: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(EPIC_PY), *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _init_fresh_git_repo(repo: Path, env: dict[str, str]) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    assert _git(repo, env, "init", "-b", "main").returncode == 0
    assert _git(repo, env, "config", "user.name", "Stranger Dev").returncode == 0
    assert _git(repo, env, "config", "user.email", "stranger@example.com").returncode == 0
    (repo / "README.md").write_text("# Stranger Repo\n\nMinimal project.\n", encoding="utf-8")
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "hello.py").write_text(
        'def greet() -> str:\n    return "initial"\n',
        encoding="utf-8",
    )


def _extract_runtime_json(html_text: str) -> dict[str, Any]:
    m = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_text, flags=re.DOTALL)
    if not m:
        m = re.search(r"const\s+RUNTIME\s*=\s*(\{.*?\});", html_text, flags=re.DOTALL)
    assert m is not None, "Could not locate RUNTIME JSON payload in rendered dashboard HTML"
    return json.loads(m.group(1))


# ---------------------------------------------------------------------------
# 1. Zero-Tax Non-Autopilot Stranger Subprocess E2E
# ---------------------------------------------------------------------------


def test_v190_zero_tax_non_autopilot_stranger_e2e(tmp_path: Path) -> None:
    env = _isolated_cli_env(tmp_path / "home_zero_tax")
    repo = tmp_path / "zero_tax_repo"
    _init_fresh_git_repo(repo, env)

    # 1. Fresh eos init without Autopilot or governance configured
    init_res = _eos(repo, env, "init", "--repo", str(repo), "--yes", "--no-open")
    assert init_res.returncode == 0, init_res.stdout + init_res.stderr
    epic_dir = repo / "specs" / "EPIC_000_EOS"
    assert (epic_dir / "_cns" / "EPIC.md").is_file()
    assert not (repo / "eos" / "mandates.yaml").exists()

    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "chore: initial EOS zero-tax repo").returncode == 0

    # 2. doctor --no-global --strict must pass cleanly with ZERO DOC-19 findings/noise
    doc_res = _eos(repo, env, "doctor", "--repo", str(repo), "--no-global", "--strict", "--json")
    assert doc_res.returncode == 0, doc_res.stdout + doc_res.stderr
    doc_payload = json.loads(doc_res.stdout)
    doc19_findings = [f for f in (doc_payload.get("findings") or []) if f.get("code") == "DOC-19"]
    assert doc19_findings == [], f"Unexpected DOC-19 noise on unconfigured repo: {doc19_findings}"

    # 3. cns_board_poll.py hook must emit ZERO mandate/decision noise
    hook_in = json.dumps({"cwd": str(repo), "conversation_id": "conv-zero-tax"})
    hook_proc = subprocess.run(
        [sys.executable, str(BOARD_POLL_PY)],
        input=hook_in,
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert hook_proc.returncode == 0, hook_proc.stderr
    hook_out = json.loads(hook_proc.stdout.strip() or "{}")
    assert hook_out == {}, f"Expected silent zero-tax hook output, got: {hook_out}"

    # 4. Static dashboard build exposes autopilot_enabled=False, governance_configured=False
    site_out = repo / ".eos-site"
    site_res = _eos(repo, env, "site", "build", "--repo", str(repo), "--out", str(site_out))
    assert site_res.returncode == 0, site_res.stdout + site_res.stderr
    html_text = (site_out / "index.html").read_text(encoding="utf-8")
    runtime = _extract_runtime_json(html_text)
    assert runtime["autopilot_enabled"] is False
    assert runtime["governance_configured"] is False

    # 5. Normal claim -> verify -> release -> check-pr workflow works with zero friction
    assert _git(repo, env, "checkout", "-b", "feat/zero-tax-card").returncode == 0
    new_res = _eos(
        repo,
        env,
        "new",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--title",
        "Zero-tax greeting",
        "--stage",
        "S1",
        "--owns-paths",
        "app/hello.py",
        "--scope",
        "Update greet()",
    )
    assert new_res.returncode == 0, new_res.stdout + new_res.stderr

    claim_res = _eos(
        repo,
        env,
        "claim",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-a",
        "--owns-paths",
        "app/hello.py",
    )
    assert claim_res.returncode == 0, claim_res.stdout + claim_res.stderr

    (repo / "app" / "hello.py").write_text('def greet() -> str:\n    return "zero-tax"\n', encoding="utf-8")

    verify_res = _eos(
        repo,
        env,
        "verify",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--",
        sys.executable,
        "-c",
        "import runpy; assert runpy.run_path('app/hello.py')['greet']() == 'zero-tax'",
    )
    assert verify_res.returncode == 0, verify_res.stdout + verify_res.stderr

    release_res = _eos(
        repo,
        env,
        "release",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-a",
        "--status",
        "done",
        "--skeptic-by",
        "auditor-b",
        "--note",
        "Verified",
    )
    assert release_res.returncode == 0, release_res.stdout + release_res.stderr

    assert _eos(repo, env, "checkpoint", "--epic", str(epic_dir)).returncode == 0
    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "feat: S1-03 zero-tax verified").returncode == 0

    check_res = _eos(
        repo,
        env,
        "check-pr",
        "--repo",
        str(repo),
        "--epic",
        str(epic_dir),
        "--cards",
        "S1-03",
        "--strict",
        "--base",
        "main",
        "--head",
        "HEAD",
        "--format",
        "json",
    )
    assert check_res.returncode == 0, check_res.stdout + check_res.stderr
    assert json.loads(check_res.stdout)["passed"] is True


# ---------------------------------------------------------------------------
# 2. Full v1.9.0 Stranger Subprocess E2E
# ---------------------------------------------------------------------------


def test_v190_full_governance_rollback_intake_graphrag_stranger_e2e(tmp_path: Path) -> None:
    env = _isolated_cli_env(tmp_path / "home_full_v19")
    repo = tmp_path / "full_v19_repo"
    _init_fresh_git_repo(repo, env)

    # 1. Init repo & install github_bridge + theory modules via real installer
    assert _eos(repo, env, "init", "--repo", str(repo), "--yes", "--no-open").returncode == 0
    epic_dir = repo / "specs" / "EPIC_000_EOS"
    mod_install = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "install.py"),
            "--destination",
            str(repo),
            "--upgrade",
            "--with-module",
            "github_bridge",
            "--with-module",
            "theory",
        ],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert mod_install.returncode == 0, mod_install.stdout + mod_install.stderr

    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "chore: initial v1.9.0 repo").returncode == 0

    # 2. mandate templates / constitution / lint / simulate / activate
    tpl_res = _eos(repo, env, "mandate", "templates", "--repo", str(repo), "--json")
    assert tpl_res.returncode == 0, tpl_res.stdout + tpl_res.stderr
    assert len(json.loads(tpl_res.stdout)["templates"]) >= 9

    con_res = _eos(repo, env, "mandate", "constitution", "--repo", str(repo), "--json")
    assert con_res.returncode == 0, con_res.stdout + con_res.stderr
    assert "eos/constitution.yaml" in json.loads(con_res.stdout)["constitutional_immutable_paths"]

    mand_yaml = repo / "eos" / "mandates.yaml"
    mand_yaml.write_text(
        yaml.safe_dump(
            {
                "version": 1,
                "self_improvement_tier": "L1",
                "rules": [
                    {
                        "id": "allow-s1",
                        "verdict": "allow",
                        "when": {"field": "stage", "op": "eq", "value": "S1"},
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    lint_res = _eos(repo, env, "mandate", "lint", "--repo", str(repo), "--json")
    assert lint_res.returncode == 0, lint_res.stdout + lint_res.stderr
    assert json.loads(lint_res.stdout)["ok"] is True

    scen_file = tmp_path / "scenarios.json"
    scen_file.write_text(json.dumps([{"name": "s1-stage", "context": {"stage": "S1"}}]), encoding="utf-8")
    sim_res = _eos(repo, env, "mandate", "simulate", "--scenarios", str(scen_file), "--repo", str(repo), "--json")
    assert sim_res.returncode == 0, sim_res.stdout + sim_res.stderr
    assert len(json.loads(sim_res.stdout)["results"]) == 1

    act_res = _eos(repo, env, "mandate", "activate", "--file", str(mand_yaml), "--confirm", "--repo", str(repo), "--json")
    assert act_res.returncode == 0, act_res.stdout + act_res.stderr
    assert json.loads(act_res.stdout)["ok"] is True

    assert _git(repo, env, "add", "eos/mandates.yaml").returncode == 0
    assert _git(repo, env, "commit", "-m", "chore: activate mandates").returncode == 0

    # 3. DEC-* unconditional claim block (even with --ack-precedence) -> decide resolve -> claim/verify/release -> decide rollback
    assert _git(repo, env, "checkout", "-b", "feat/v190-e2e").returncode == 0
    assert _eos(
        repo,
        env,
        "new",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--title",
        "Implement API",
        "--stage",
        "S1",
        "--owns-paths",
        "app/hello.py",
    ).returncode == 0

    # Register pending DEC-001 blocking S1-03 via real CLI `decide register`
    reg_proc = _eos(
        repo,
        env,
        "decide",
        "register",
        "DEC-001",
        "--title",
        "Choose API format",
        "--blocked-cards",
        "S1-03",
        "--target-paths",
        "app/hello.py",
        "--repo",
        str(repo),
        "--json",
    )
    assert reg_proc.returncode == 0, reg_proc.stdout + reg_proc.stderr

    blocked_claim = _eos(
        repo,
        env,
        "claim",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-a",
        "--ack-precedence",
        "override-all",
    )
    assert blocked_claim.returncode != 0
    combined_blk = (blocked_claim.stdout + blocked_claim.stderr).lower()
    assert "dec-001" in combined_blk or "decision" in combined_blk

    res_dec = _eos(
        repo,
        env,
        "decide",
        "resolve",
        "DEC-001",
        "--resolution",
        "Use JSON REST response",
        "--actor",
        "human",
        "--repo",
        str(repo),
        "--json",
    )
    assert res_dec.returncode == 0, res_dec.stdout + res_dec.stderr

    assert _eos(
        repo,
        env,
        "claim",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-a",
        "--owns-paths",
        "app/hello.py",
    ).returncode == 0
    (repo / "app" / "hello.py").write_text('def greet() -> str:\n    return "api-v1"\n', encoding="utf-8")
    assert _eos(
        repo,
        env,
        "verify",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--",
        sys.executable,
        "-c",
        "import runpy; assert runpy.run_path('app/hello.py')['greet']() == 'api-v1'",
    ).returncode == 0
    assert _eos(
        repo,
        env,
        "release",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-a",
        "--status",
        "done",
        "--skeptic-by",
        "auditor-b",
        "--note",
        "Verified",
    ).returncode == 0
    assert _eos(repo, env, "checkpoint", "--epic", str(epic_dir)).returncode == 0
    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "feat: implement S1-03").returncode == 0

    rb_dry = _eos(repo, env, "decide", "rollback", "DEC-001", "--dry-run", "--repo", str(repo), "--json")
    assert rb_dry.returncode == 0, rb_dry.stdout + rb_dry.stderr
    rb_preview = json.loads(rb_dry.stdout)
    assert rb_preview["dry_run"] is True
    preview_sha = rb_preview["preview_sha256"]

    rb_exec = _eos(
        repo,
        env,
        "decide",
        "rollback",
        "DEC-001",
        "--confirm-sha",
        preview_sha,
        "--reason",
        "Revisit API contract",
        "--narrow-rule",
        "--repo",
        str(repo),
        "--json",
    )
    assert rb_exec.returncode == 0, rb_exec.stdout + rb_exec.stderr
    rb_out = json.loads(rb_exec.stdout)
    assert rb_out["saga_status"] == "COMPLETE"
    assert "S1-03" in rb_out["parked_cards"]

    # 4. intake sync-github --event-json
    gh_events = tmp_path / "gh_events.json"
    gh_events.write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "number": 11,
                        "html_url": "https://github.com/octo/demo/issues/11",
                        "title": "Public question",
                        "body": "How does greet work?",
                        "user": {"login": "stranger-user"},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    gh_res = _eos(
        repo,
        env,
        "intake",
        "sync-github",
        "--event-json",
        str(gh_events),
        "--repo-slug",
        "octo/demo",
        "--repo",
        str(repo),
        "--json",
    )
    assert gh_res.returncode == 0, gh_res.stdout + gh_res.stderr
    gh_payload = json.loads(gh_res.stdout)
    assert len(gh_payload["ingested"]) == 1

    # 5. knowledge impact + recall --graph-weight 0.5
    assert _eos(
        repo,
        env,
        "new",
        "KFL-001",
        "--epic",
        str(epic_dir),
        "--title",
        "Root Knowledge Note",
        "--stage",
        "KFL",
        "--scope",
        "GraphRAG root governance guideline.",
    ).returncode == 0
    assert _eos(
        repo,
        env,
        "new",
        "KFL-002",
        "--epic",
        str(epic_dir),
        "--title",
        "Derived Note",
        "--stage",
        "KFL",
        "--depends-on",
        "KFL-001",
        "--scope",
        "Derived guidance from KFL-001.",
    ).returncode == 0

    k_imp = _eos(repo, env, "knowledge", "impact", "KFL-001", "--epic", str(epic_dir), "--repo", str(repo), "--json")
    assert k_imp.returncode == 0, k_imp.stdout + k_imp.stderr
    assert "KFL-002" in json.loads(k_imp.stdout)["impacted_cards"]

    rec_res = _eos(repo, env, "recall", "GraphRAG", "--graph-weight", "0.5", "--repo", str(repo), "--json")
    assert rec_res.returncode == 0, rec_res.stdout + rec_res.stderr
    assert json.loads(rec_res.stdout)["meta"]["graph_weight"] == 0.5

    # 5b. v1.9.0 operational add-ons: wait-human -> resume-human + reversible archive/trash/restore
    wh_res = _eos(
        repo,
        env,
        "wait-human",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--kind",
        "login",
        "--reason",
        "Need OAuth login approval",
        "--json",
    )
    assert wh_res.returncode == 0, wh_res.stdout + wh_res.stderr
    rh_res = _eos(
        repo,
        env,
        "resume-human",
        "S1-03",
        "--epic",
        str(epic_dir),
        "--actor",
        "human",
        "--note",
        "OAuth granted",
        "--json",
    )
    assert rh_res.returncode == 0, rh_res.stdout + rh_res.stderr

    arch_res = _eos(repo, env, "archive", "KFL-002", "--epic", str(epic_dir), "--reason", "Done", "--json")
    assert arch_res.returncode == 0, arch_res.stdout + arch_res.stderr
    unarch_res = _eos(repo, env, "unarchive", "KFL-002", "--epic", str(epic_dir), "--json")
    assert unarch_res.returncode == 0, unarch_res.stdout + unarch_res.stderr
    tr_res = _eos(repo, env, "trash", "KFL-002", "--epic", str(epic_dir), "--reason", "Duplicate", "--json")
    assert tr_res.returncode == 0, tr_res.stdout + tr_res.stderr
    rst_res = _eos(repo, env, "restore", "KFL-002", "--epic", str(epic_dir), "--json")
    assert rst_res.returncode == 0, rst_res.stdout + rst_res.stderr

    # Re-render epic DAG/LEDGER/STATE cleanly before strict Doctor check
    assert _eos(repo, env, "render", "--epic", str(epic_dir)).returncode == 0

    # 6. doctor --no-global --strict passes cleanly on the full v1.9.0 repo before intentional tamper
    doc_clean = _eos(repo, env, "doctor", "--repo", str(repo), "--no-global", "--strict", "--json")
    assert doc_clean.returncode == 0, doc_clean.stdout + doc_clean.stderr

    # Commit the v1.9.0 add-on card state updates before branching for the tamper test
    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "chore: commit wait-human and lifecycle state").returncode == 0

    # 7. Rolled-back DEC-001 still blocks overlapping owns_paths (`app/hello.py`), while
    #    non-overlapping `app/tamper_target.py` verifies `check-pr --strict` acceptance tampering.
    assert _git(repo, env, "checkout", "-b", "feat/tamper-check", "main").returncode == 0
    assert _eos(
        repo,
        env,
        "new",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--title",
        "Tamper test card",
        "--stage",
        "S1",
        "--owns-paths",
        "app/tamper_target.py",
    ).returncode == 0
    overlap_blk = _eos(
        repo,
        env,
        "claim",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-b",
        "--owns-paths",
        "app/hello.py",
    )
    assert overlap_blk.returncode != 0
    assert "DEC-001" in (overlap_blk.stdout + overlap_blk.stderr)
    assert _eos(
        repo,
        env,
        "claim",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-b",
        "--owns-paths",
        "app/tamper_target.py",
    ).returncode == 0
    (repo / "app" / "tamper_target.py").write_text('def greet() -> str:\n    return "clean-v2"\n', encoding="utf-8")
    assert _eos(
        repo,
        env,
        "verify",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--",
        sys.executable,
        "-c",
        "import runpy; assert runpy.run_path('app/tamper_target.py')['greet']() == 'clean-v2'",
    ).returncode == 0

    # Tamper acceptance criteria in S1-04.md AFTER verify
    cpath = epic_dir / "_cns" / "work" / "S1-04.md"
    cpath.write_text(cpath.read_text(encoding="utf-8") + "\n- [ ] Weakened acceptance\n", encoding="utf-8")
    assert _eos(
        repo,
        env,
        "release",
        "S1-04",
        "--epic",
        str(epic_dir),
        "--agent",
        "worker-b",
        "--status",
        "done",
        "--skeptic-by",
        "auditor-c",
        "--note",
        "Done",
    ).returncode == 0
    assert _eos(repo, env, "checkpoint", "--epic", str(epic_dir)).returncode == 0
    assert _git(repo, env, "add", ".").returncode == 0
    assert _git(repo, env, "commit", "-m", "feat: commit tampered acceptance").returncode == 0

    chk_fail = _eos(
        repo,
        env,
        "check-pr",
        "--repo",
        str(repo),
        "--epic",
        str(epic_dir),
        "--cards",
        "S1-04",
        "--strict",
        "--base",
        "main",
        "--head",
        "HEAD",
        "--format",
        "json",
    )
    assert chk_fail.returncode == 1, chk_fail.stdout + chk_fail.stderr
    assert json.loads(chk_fail.stdout)["passed"] is False
