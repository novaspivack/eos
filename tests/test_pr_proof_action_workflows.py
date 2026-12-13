"""Tests for EOS PR Proof GitHub Action, reusable workflow, 5-line caller, and fork-PR safe commenter."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


WORKFLOW_PATHS: tuple[Path, ...] = (
    ROOT / "actions" / "cns-proof-check" / "action.yml",
    ROOT / ".github" / "workflows" / "cns-pr-proof-reusable.yml",
    ROOT / "examples" / "ci" / "cns-pr-proof.yml",
    ROOT / "examples" / "ci" / "cns-pr-proof-fork-comment.yml",
    ROOT / "examples" / "ci" / "cns-github-bridge.yml",
)


def _extract_embedded_python(run_script: str) -> str:
    m = re.search(r"python3?\s+- <<'PY'\n(.*?)\n\s*PY\b", run_script, re.DOTALL)
    assert m, "Could not locate embedded python heredoc in run script"
    raw_lines = m.group(1).splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
    return "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def test_all_pr_proof_workflows_and_action_yaml_security_invariants() -> None:
    for path in WORKFLOW_PATHS:
        assert path.is_file(), f"Missing workflow/action file: {path}"
        raw = path.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw)
        assert isinstance(doc, dict), f"Invalid YAML object in {path}"

        # Never use pull_request_target trigger anywhere (prevents PwnRequest RCE)
        non_comment = "\n".join(ln for ln in raw.splitlines() if not ln.lstrip().startswith("#"))
        assert "pull_request_target" not in non_comment, f"Forbidden pull_request_target in {path}"
        on_block = doc.get("on", doc.get(True))
        if isinstance(on_block, dict):
            assert "pull_request_target" not in on_block, f"Forbidden pull_request_target trigger in {path}"
        elif isinstance(on_block, list):
            assert "pull_request_target" not in on_block, f"Forbidden pull_request_target trigger in {path}"
        assert "git add -A" not in raw, f"Forbidden git add -A in {path}"

        # Never interpolate ${{ github.event.* }} or ${{ inputs.* }} directly in run: scripts
        jobs = doc.get("jobs") if isinstance(doc.get("jobs"), dict) else {}
        for job in jobs.values():
            for step in job.get("steps") or []:
                run_body = str(step.get("run") or "")
                assert "${{ github.event." not in run_body, f"Unsafe event interpolation in run: of {path}"
                assert "${{ inputs." not in run_body, f"Unsafe inputs interpolation in run: of {path}"
        runs = doc.get("runs") if isinstance(doc.get("runs"), dict) else {}
        for step in runs.get("steps") or []:
            run_body = str(step.get("run") or "")
            assert "${{ github.event." not in run_body, f"Unsafe event interpolation in action run: of {path}"
            assert "${{ inputs." not in run_body, f"Unsafe inputs interpolation in action run: of {path}"

    # 1. Composite action schema checks
    action_doc = yaml.safe_load((ROOT / "actions" / "cns-proof-check" / "action.yml").read_text(encoding="utf-8"))
    for req_in in ("epic", "cards", "strict", "strict-scope", "require-cross-model", "fail-on-unlinked", "eos-version", "upsert-comment"):
        assert req_in in action_doc["inputs"]
    for req_out in ("verdict", "proof-json-path", "proof-md-path"):
        assert req_out in action_doc["outputs"]
    action_raw = (ROOT / "actions" / "cns-proof-check" / "action.yml").read_text(encoding="utf-8")
    assert "git rev-parse --is-shallow-repository" in action_raw
    assert "GITHUB_STEP_SUMMARY" in action_raw
    assert "eos-proof-packet" in action_raw
    assert "eos.epic" not in action_raw
    assert '"check-pr"' in action_raw

    # 2. Reusable workflow checks
    reusable_doc = yaml.safe_load((ROOT / ".github" / "workflows" / "cns-pr-proof-reusable.yml").read_text(encoding="utf-8"))
    reusable_on = reusable_doc.get("on", reusable_doc.get(True))
    assert "workflow_call" in reusable_on
    assert reusable_doc["permissions"] == {}
    pr_job = reusable_doc["jobs"]["pr-proof"]
    assert pr_job["permissions"]["contents"] == "read"
    assert pr_job["concurrency"]["cancel-in-progress"] is True
    assert pr_job["steps"][0]["with"]["fetch-depth"] == 0

    # 3. 5-line caller template checks (covers both pull_request AND direct push to main)
    caller_doc = yaml.safe_load((ROOT / "examples" / "ci" / "cns-pr-proof.yml").read_text(encoding="utf-8"))
    caller_on = caller_doc.get("on", caller_doc.get(True))
    assert "pull_request" in caller_on
    assert "push" in caller_on
    assert caller_on["push"]["branches"] == ["main"]
    assert caller_doc["permissions"]["contents"] == "read"
    assert "cns-pr-proof-reusable.yml@" in caller_doc["jobs"]["eos-proof"]["uses"]

    # 4. Fork-PR safe workflow_run commenter checks
    fork_doc = yaml.safe_load((ROOT / "examples" / "ci" / "cns-pr-proof-fork-comment.yml").read_text(encoding="utf-8"))
    fork_on = fork_doc.get("on", fork_doc.get(True))
    assert "workflow_run" in fork_on
    assert fork_doc["permissions"] == {}
    fork_job = fork_doc["jobs"]["comment-fork-pr"]
    assert "contents" not in fork_job["permissions"]
    assert fork_job["permissions"]["pull-requests"] == "write"
    assert "actions/checkout" not in (ROOT / "examples" / "ci" / "cns-pr-proof-fork-comment.yml").read_text(encoding="utf-8")

    # 5. Upgraded cns-github-bridge.yml includes check-pr opt-in flag
    bridge_raw = (ROOT / "examples" / "ci" / "cns-github-bridge.yml").read_text(encoding="utf-8")
    assert "CNS_PR_PROOF_STRICT" in bridge_raw
    assert "check-pr" in bridge_raw


def test_fork_commenter_sanitizer_strips_xss_comments_bidi_and_truncates() -> None:
    fork_doc = yaml.safe_load((ROOT / "examples" / "ci" / "cns-pr-proof-fork-comment.yml").read_text(encoding="utf-8"))
    script_src = _extract_embedded_python(fork_doc["jobs"]["comment-fork-pr"]["steps"][1]["run"])

    ns: dict[str, object] = {}
    # Load only the pure function definition without executing the top-level GitHub API calls
    fn_match = re.search(r"def sanitize_artifact_markdown\(.*?\n\s*return body\n", script_src, re.DOTALL)
    assert fn_match
    code = "import re\nMAX_COMMENT_CHARS = 65000\nMARKER = '<!-- eos-pr-summary -->'\n" + fn_match.group(0)
    exec(compile(code, "fork_sanitizer.py", "exec"), ns)  # noqa: S102
    sanitize = ns["sanitize_artifact_markdown"]

    dirty = (
        "<!-- eos-pr-summary -->\n"
        "<!-- sneaky hidden comment -->\n"
        "<script>alert(1)</script>\n"
        '<img src="x" onclick="evil()">\n'
        "\x1b[31mRed\u202eBidi\n"
        + ("A" * 70000)
    )
    cleaned = sanitize(dirty)
    assert cleaned.startswith("<!-- eos-pr-summary -->\n")
    assert len(cleaned) <= 65000
    assert "<script>" not in cleaned
    assert "sneaky hidden comment" not in cleaned
    assert "onclick=" not in cleaned
    assert "\x1b" not in cleaned
    assert "\u202e" not in cleaned


def test_action_embedded_runner_passes_on_verified_pr_and_blocks_shallow_clone(tmp_path: Path) -> None:
    repo = tmp_path / "act_repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".cns-local/\n.cns-board/\n.cns-site/\n**/.cns.lock\n"
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"])
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Action Test Epic", light=True)
    (repo / "src").mkdir()
    (repo / "src" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    ep = epic_mod.load_epic(ep_dir)
    cpath = epic_mod.new_card(
        ep,
        "S1-01",
        "Action Verified Card",
        "S1",
        status="todo",
        owns_paths=["src/mod.py"],
        acceptance="- [x] Ready",
    )
    epic_mod.claim_card(ep, "S1-01", agent="claude-dev")
    (repo / "src" / "mod.py").write_text("x = 2\n", encoding="utf-8")
    ok_script = tmp_path / "ok.py"
    ok_script.write_text("print('ok')\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "feature")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, str(ok_script)], agent="claude-dev")
    epic_mod.set_status(ep, "S1-01", "done", "Verified")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "mark done")
    head_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    action_doc = yaml.safe_load((ROOT / "actions" / "cns-proof-check" / "action.yml").read_text(encoding="utf-8"))
    script_src = _extract_embedded_python(action_doc["runs"]["steps"][1]["run"])
    runner = tmp_path / "run_action.py"
    runner.write_text(script_src, encoding="utf-8")

    gh_out = tmp_path / "gh_output.txt"
    gh_summary = tmp_path / "gh_summary.md"
    temp_dir = tmp_path / "runner_temp"
    temp_dir.mkdir()
    pr_payload = {
        "number": 55,
        "title": "feat: S1-01",
        "body": "",
        "base": {"sha": base_sha, "ref": "main", "repo": {"full_name": "acme/demo", "fork": False}},
        "head": {"sha": head_sha, "ref": "feat/s1-01", "repo": {"full_name": "acme/demo", "fork": False}},
    }

    env = {
        **os.environ,
        "INPUT_EPIC": "",
        "INPUT_CARDS": "",
        "INPUT_STRICT": "true",
        "INPUT_STRICT_SCOPE": "false",
        "INPUT_REQUIRE_CROSS_MODEL": "false",
        "INPUT_FAIL_ON_UNLINKED": "true",
        "INPUT_EOS_VERSION": "",
        "INPUT_UPSERT_COMMENT": "false",
        "INPUT_BASE_REF": base_sha,
        "INPUT_HEAD_REF": head_sha,
        "GH_TOKEN": "",
        "GH_REPOSITORY": "acme/demo",
        "GH_PR_JSON": json.dumps(pr_payload),
        "RUNNER_TEMP_DIR": str(temp_dir),
        "GITHUB_OUTPUT": str(gh_out),
        "GITHUB_STEP_SUMMARY": str(gh_summary),
    }
    proc = subprocess.run([sys.executable, str(runner)], cwd=repo, env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out_txt = gh_out.read_text(encoding="utf-8")
    assert "verdict=pass_verified" in out_txt
    assert "<!-- eos-pr-summary -->" in gh_summary.read_text(encoding="utf-8")
    pkt = json.loads((temp_dir / "eos-proof" / "eos-proof-packet.json").read_text(encoding="utf-8"))
    assert pkt["pr_number"] == 55

    # Shallow clone fails closed in action runner
    shallow = tmp_path / "shallow_act"
    subprocess.run(["git", "clone", "--depth=1", f"file://{repo}", str(shallow)], check=True, capture_output=True, text=True)
    gh_out_sh = tmp_path / "gh_output_sh.txt"
    proc_sh = subprocess.run(
        [sys.executable, str(runner)],
        cwd=shallow,
        env={**env, "GITHUB_OUTPUT": str(gh_out_sh)},
        capture_output=True,
        text=True,
    )
    assert proc_sh.returncode == 1
    assert "verdict=error_shallow_clone" in gh_out_sh.read_text(encoding="utf-8")
    assert "fetch-depth: 0" in proc_sh.stderr


def test_fork_commenter_rejects_spoofed_pr_number_and_mismatched_sha() -> None:
    import pytest

    fork_doc = yaml.safe_load((ROOT / "examples" / "ci" / "cns-pr-proof-fork-comment.yml").read_text(encoding="utf-8"))
    script_src = _extract_embedded_python(fork_doc["jobs"]["comment-fork-pr"]["steps"][1]["run"])

    fn_match = re.search(
        r"def resolve_verified_pr_number\(.*?\n\s*return cand_pr\n",
        script_src,
        re.DOTALL,
    )
    assert fn_match
    ns: dict[str, object] = {}
    exec(compile(fn_match.group(0), "fork_pr_verify.py", "exec"), ns)  # noqa: S102
    resolve_pr = ns["resolve_verified_pr_number"]

    head_sha = "abc1234567890"
    wf_prs = [{"number": 42, "head": {"sha": head_sha}}]

    # 1. Spoofed pr_number (#999) when workflow_run.pull_requests specifies #42 -> fail closed!
    with pytest.raises(ValueError, match="does not match workflow_run.pull_requests"):
        resolve_pr(999, head_sha, wf_prs, lambda n: {"number": n, "state": "open", "head": {"sha": head_sha}})

    # 2. Fork PR where workflow_run.pull_requests is empty, but live API PR head.sha mismatches -> fail closed!
    with pytest.raises(ValueError, match="does not match workflow_run.head_sha"):
        resolve_pr(42, head_sha, [], lambda n: {"number": n, "state": "open", "head": {"sha": "deadbeef"}})

    # 3. Closed PR -> fail closed!
    with pytest.raises(ValueError, match="expected 'open'"):
        resolve_pr(42, head_sha, [], lambda n: {"number": n, "state": "closed", "head": {"sha": head_sha}})

    # 4. Valid open PR matching head_sha -> accepted!
    assert resolve_pr(42, head_sha, wf_prs, lambda n: {"number": n, "state": "open", "head": {"sha": head_sha}}) == 42
    assert resolve_pr(None, head_sha, wf_prs, lambda n: {"number": n, "state": "open", "head": {"sha": head_sha}}) == 42


def test_action_embedded_runner_verifies_direct_push_events_and_fails_closed(tmp_path: Path) -> None:
    repo = tmp_path / "push_act_repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    (repo / ".gitignore").write_text(
        ".cns-local/\n.cns-board/\n.cns-site/\n**/.cns.lock\n"
        ".eos-local/\n.eos-board/\n.eos-site/\n**/.eos.lock\n__pycache__/\n*.py[cod]\n",
        encoding="utf-8",
    )
    installer.install(repo, modules=["github_bridge"])
    ep_dir = repo / "specs" / "EPIC_001_PSH"
    epic_mod.init_epic(ep_dir, "EPIC_001_PSH", "Push Action Test Epic", light=True)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("v = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    before_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Direct Push Card",
        "S1",
        status="todo",
        owns_paths=["src/app.py"],
        acceptance="- [x] Verified",
    )
    epic_mod.claim_card(ep, "S1-01", agent="dev-direct")
    (repo / "src" / "app.py").write_text("v = 2\n", encoding="utf-8")
    ok_script = tmp_path / "ok_push.py"
    ok_script.write_text("print('ok')\n", encoding="utf-8")
    epic_mod.run_card_verification(ep, "S1-01", [sys.executable, str(ok_script)], agent="dev-direct")
    epic_mod.release_card(ep, "S1-01", agent="dev-direct", status="done", note="Verified")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "feat: S1-01 verified direct push")
    push_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    action_doc = yaml.safe_load((ROOT / "actions" / "cns-proof-check" / "action.yml").read_text(encoding="utf-8"))
    script_src = _extract_embedded_python(action_doc["runs"]["steps"][1]["run"])
    runner = tmp_path / "run_push_action.py"
    runner.write_text(script_src, encoding="utf-8")

    gh_out = tmp_path / "push_gh_output.txt"
    gh_summary = tmp_path / "push_gh_summary.md"
    temp_dir = tmp_path / "push_runner_temp"
    temp_dir.mkdir()
    push_env = {
        **os.environ,
        "INPUT_EPIC": "",
        "INPUT_CARDS": "",
        "INPUT_STRICT": "true",
        "INPUT_STRICT_SCOPE": "false",
        "INPUT_REQUIRE_CROSS_MODEL": "false",
        "INPUT_FAIL_ON_UNLINKED": "true",
        "INPUT_EOS_VERSION": "",
        "INPUT_UPSERT_COMMENT": "true",
        "INPUT_BASE_REF": "",
        "INPUT_HEAD_REF": "",
        "GH_TOKEN": "",
        "GH_REPOSITORY": "acme/demo",
        "GH_EVENT_NAME": "push",
        "GH_EVENT_BEFORE": before_sha,
        "GH_SHA": push_sha,
        "GH_PR_JSON": "null",
        "RUNNER_TEMP_DIR": str(temp_dir),
        "GITHUB_OUTPUT": str(gh_out),
        "GITHUB_STEP_SUMMARY": str(gh_summary),
    }
    proc = subprocess.run([sys.executable, str(runner)], cwd=repo, env=push_env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "verdict=pass_verified" in gh_out.read_text(encoding="utf-8")
    assert "<!-- eos-pr-summary -->" in gh_summary.read_text(encoding="utf-8")

    # 1. Rogue direct push editing owned src/app.py after verify fails closed with drift
    (repo / "src" / "app.py").write_text("v = 999\n", encoding="utf-8")
    _git(repo, "add", "src/app.py")
    _git(repo, "commit", "-qm", "chore: unverified rogue direct push on owned file")
    bad_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    gh_out_bad = tmp_path / "push_gh_output_bad.txt"
    bad_env = {
        **push_env,
        "GH_EVENT_BEFORE": push_sha,
        "GH_SHA": bad_sha,
        "GITHUB_OUTPUT": str(gh_out_bad),
    }
    proc_bad = subprocess.run([sys.executable, str(runner)], cwd=repo, env=bad_env, capture_output=True, text=True)
    assert proc_bad.returncode == 1
    assert "verdict=fail_stale_or_invalid_evidence" in gh_out_bad.read_text(encoding="utf-8")

    # 2. Rogue direct push adding an unowned file with no linked card fails closed with fail_no_linked_cards
    (repo / "src" / "rogue_unlinked.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "src/rogue_unlinked.py")
    _git(repo, "commit", "-qm", "chore: unlinked direct push")
    bad_sha2 = _git(repo, "rev-parse", "HEAD").stdout.strip()
    gh_out_bad2 = tmp_path / "push_gh_output_bad2.txt"
    bad_env2 = {
        **push_env,
        "GH_EVENT_BEFORE": bad_sha,
        "GH_SHA": bad_sha2,
        "GITHUB_OUTPUT": str(gh_out_bad2),
    }
    proc_bad2 = subprocess.run([sys.executable, str(runner)], cwd=repo, env=bad_env2, capture_output=True, text=True)
    assert proc_bad2.returncode == 1
    assert "verdict=fail_no_linked_cards" in gh_out_bad2.read_text(encoding="utf-8")
