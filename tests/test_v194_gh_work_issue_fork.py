"""Regression tests for P1-2 & P2-5: Draft PR verify command syntax & holdout_paths union in fork gates."""

from __future__ import annotations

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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402
from modules.github_bridge import bridge as gh_bridge  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo_with_holdouts(tmp_path: Path, name: str = "fork_holdout_repo") -> tuple[Path, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(".eos-local/\ninternal/\n", encoding="utf-8")
    installer.install(repo, modules=("github_bridge",))

    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_data["holdout"] = {"paths": ["holdouts/**", "evals/secret_dir"]}
    cfg_path.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Holdout Fork Test", light=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo, ep_dir


def _extract_embedded_python(run_script: str) -> str:
    m = re.search(r"python\s+- <<'PY'\n(.*?)\n\s*PY\b", run_script, re.DOTALL)
    assert m, "Could not locate embedded python heredoc in workflow step"
    raw_lines = m.group(1).splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
    return "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"


def test_draft_pr_body_uses_positional_card_id_for_epic_verify(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo_with_holdouts(tmp_path, "draft_pr_cmd_repo")
    issue = {
        "number": 201,
        "title": "Fix parser edge case",
        "html_url": "https://github.com/acme/demo/issues/201",
        "state": "open",
        "user": {"login": "contrib"},
        "labels": [{"name": "eos:approved"}],
        "body": "## Objective\nFix parser.\n## Owns Paths\n- `src/parser.py`\n## Stage\nS1\n",
    }
    res = gh_bridge.work_issue(
        ep_dir,
        201,
        fork=True,
        contributor="contrib",
        issue_json=issue,
        dry_run=True,
    )
    body = res["draft_pr_body"]
    assert "python eos/epic.py verify S1-01 --epic specs/EPIC_001_TST -- <your-test-command>" in body
    assert "--card " not in body


def test_work_issue_fork_blocks_holdout_paths_and_protected_paths(tmp_path: Path) -> None:
    _repo, ep_dir = _init_repo_with_holdouts(tmp_path, "work_issue_holdout_repo")

    for idx, holdout_target in enumerate(("holdouts/eval_hidden.py", "evals/secret_dir/cases.json"), start=1):
        issue = {
            "number": 300 + idx,
            "title": f"Touch holdout {holdout_target}",
            "html_url": f"https://github.com/acme/demo/issues/{300 + idx}",
            "state": "open",
            "user": {"login": "extuser"},
            "labels": [{"name": "eos:approved"}],
            "body": f"## Objective\nModify holdout.\n## Owns Paths\n- `{holdout_target}`\n",
        }
        with pytest.raises(gh_bridge.GitHubBridgeGateError) as exc_info:
            gh_bridge.work_issue(
                ep_dir,
                300 + idx,
                fork=True,
                contributor="extuser",
                issue_json=issue,
                dry_run=True,
            )
        assert exc_info.value.decision == "deny_protected_path_in_contract"
        assert holdout_target in exc_info.value.details["protected_path_hits"]


def test_fork_coordinator_workflow_blocks_holdout_paths_in_issue_and_pr_jobs(tmp_path: Path) -> None:
    repo, ep_dir = _init_repo_with_holdouts(tmp_path, "wf_holdout_repo")
    wf_path = ROOT / "examples" / "ci" / "eos-fork-coordinator.yml"
    doc = yaml.safe_load(wf_path.read_text(encoding="utf-8"))

    # 1. Stage 1a: fork-issue-claim rejects issue targeting holdout path
    claim_py = _extract_embedded_python(doc["jobs"]["fork-issue-claim"]["steps"][3]["run"])
    claim_script = tmp_path / "claim_holdout.py"
    claim_script.write_text(claim_py, encoding="utf-8")

    for target_path in ("holdouts/hidden.py", "evals/secret_dir/golden.json"):
        holdout_issue = {
            "number": 401,
            "title": "Claim holdout test",
            "html_url": "https://github.com/acme/demo/issues/401",
            "labels": [{"name": "eos:approved"}],
            "user": {"login": "extuser"},
            "body": f"## Owns Paths\n- `{target_path}`\n",
        }
        res_claim = subprocess.run(
            [sys.executable, str(claim_script)],
            cwd=repo,
            env={
                **os.environ,
                "GH_EVENT_NAME": "issues",
                "GH_EVENT_ACTION": "labeled",
                "GH_ACTOR": "extuser",
                "GH_ISSUE_JSON": json.dumps(holdout_issue),
                "GH_COMMENT_JSON": "null",
            },
            capture_output=True,
            text=True,
        )
        assert res_claim.returncode == 0
        assert "deny_protected_path_in_contract" in res_claim.stderr
        assert list((ep_dir / "_eos" / "work").glob("*.md")) == []

    # 2. Stage 1b: fork-pr-verify rejects fork PR touching holdout path
    pr_py = _extract_embedded_python(doc["jobs"]["fork-pr-verify"]["steps"][3]["run"])
    wrapper = tmp_path / "run_pr_verify_holdout.py"
    wrapper.write_text(
        "import io, json, urllib.request\n"
        "class _Resp(io.BytesIO):\n"
        "    def __enter__(self): return self\n"
        "    def __exit__(self, *a): return False\n"
        "urllib.request.urlopen = lambda *_a, **_kw: _Resp(json.dumps([{'filename': 'holdouts/hidden.py'}]).encode())\n"
        + pr_py,
        encoding="utf-8",
    )
    res_pr = subprocess.run(
        [sys.executable, str(wrapper)],
        cwd=repo,
        env={
            **os.environ,
            "GH_REPOSITORY": "acme/demo",
            "GH_TOKEN": "dummy-test-token",
            "GH_PR_JSON": json.dumps(
                {
                    "number": 88,
                    "title": "Fork PR touching holdout",
                    "body": "<!-- eos-pr-summary -->\nVerified by EOS",
                    "user": {"login": "extuser"},
                    "base": {"ref": "main"},
                    "head": {"repo": {"full_name": "extuser/demo", "fork": True}},
                }
            ),
        },
        capture_output=True,
        text=True,
    )
    assert res_pr.returncode == 1
    assert "modifies protected path(s): ['holdouts/hidden.py']" in res_pr.stderr
