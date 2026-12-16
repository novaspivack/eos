"""Tests for v1.6.0 CI supply-chain SHA pinning, checksum verification, and pytest-xdist parallelization."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]

SHA40_USES_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
ELAN_PINNED_URL_RE = re.compile(
    r"https://raw\.githubusercontent\.com/leanprover/elan/[0-9a-f]{40}/elan-init\.sh"
)
HEX64_RE = re.compile(r"\b[0-9a-f]{64}\b")

EXPECTED_SELF_V2_REFS: dict[str, set[str]] = {
    ".github/workflows/cns-pr-proof-reusable.yml": {
        "swarmcns/swarmcns/actions/cns-proof-check@v2",
    },
    "actions/eos-proof-check/action.yml": {
        "swarmcns/swarmcns/actions/cns-proof-check@v2",
    },
    "examples/ci/cns-pr-proof.yml": {
        "swarmcns/swarmcns/.github/workflows/cns-pr-proof-reusable.yml@v2",
    },
}
ALLOWED_LOCAL_SHIM_REFS: dict[str, set[str]] = {
    ".github/workflows/eos-pr-proof-reusable.yml": {
        "./.github/workflows/cns-pr-proof-reusable.yml",
    },
    ".github/workflows/cns-pr-proof.yml": {
        "./actions/cns-proof-check",
    },
}


def _iter_ci_yaml_files() -> list[Path]:
    files: list[Path] = []
    files.extend(sorted((ROOT / ".github" / "workflows").glob("*.yml")))
    files.extend(sorted((ROOT / "actions").rglob("action.yml")))
    files.extend(sorted((ROOT / "examples" / "ci").glob("*.yml")))
    return files


def _collect_uses_refs(doc: Any) -> list[str]:
    refs: list[str] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            uses = node.get("uses")
            if isinstance(uses, str) and uses.strip():
                refs.append(uses.strip())
            for val in node.values():
                _walk(val)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(doc)
    return refs


def test_all_workflows_and_actions_pin_third_party_uses_to_40_char_shas() -> None:
    yaml_files = _iter_ci_yaml_files()
    assert yaml_files, "Expected CI workflow and action YAML files"

    observed_self_v2: dict[str, set[str]] = {}

    for path in yaml_files:
        rel = path.relative_to(ROOT).as_posix()
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(doc, dict), f"Expected mapping YAML in {rel}"

        uses_refs = _collect_uses_refs(doc)
        for ref in uses_refs:
            if ref.startswith("swarmcns/swarmcns/"):
                observed_self_v2.setdefault(rel, set()).add(ref)
                assert ref.endswith("@v2"), (
                    f"First-party self-ref in {rel} must use floating @v2 tag: {ref!r}"
                )
            elif ref in ALLOWED_LOCAL_SHIM_REFS.get(rel, set()):
                assert (ROOT / ref[2:]).exists(), f"Missing local workflow/action target {ref!r} in {rel}"
            else:
                assert SHA40_USES_RE.fullmatch(ref), (
                    f"Unpinned third-party uses ref in {rel}: {ref!r} (expected 40-char hex SHA)"
                )

    for rel, expected_refs in EXPECTED_SELF_V2_REFS.items():
        assert observed_self_v2.get(rel) == expected_refs, (
            f"Expected intact first-party @v2 self-refs in {rel}: {expected_refs}, got {observed_self_v2.get(rel)}"
        )


def test_formal_workflow_pins_elan_init_commit_sha_and_verifies_sha256_before_exec() -> None:
    formal_path = ROOT / ".github" / "workflows" / "formal.yml"
    raw = formal_path.read_text(encoding="utf-8")
    doc = yaml.safe_load(raw)

    steps = doc["jobs"]["formal-and-chaos"]["steps"]
    elan_step = next(st for st in steps if "elan" in str(st.get("name") or "").lower())
    env = elan_step.get("env") or {}

    elan_url = str(env.get("ELAN_INIT_URL") or "")
    elan_sha = str(env.get("ELAN_INIT_SHA256") or "")
    assert ELAN_PINNED_URL_RE.fullmatch(elan_url), f"Unpinned ELAN_INIT_URL: {elan_url!r}"
    assert HEX64_RE.fullmatch(elan_sha), f"Missing/invalid ELAN_INIT_SHA256: {elan_sha!r}"
    assert "raw.githubusercontent.com/leanprover/elan/master/" not in raw

    run_script = str(elan_step["run"])
    dl_pos = run_script.index("$ELAN_INIT_URL")
    chk_pos = run_script.index("sha256sum -c -", dl_pos)
    exec_pos = run_script.index('sh "$RUNNER_TEMP/elan-init.sh"', chk_pos)
    assert dl_pos < chk_pos < exec_pos
    assert 'echo "$ELAN_INIT_SHA256  $RUNNER_TEMP/elan-init.sh" | sha256sum -c -' in run_script


def test_publish_mcp_workflow_verifies_sha256_before_extract_and_fails_closed() -> None:
    mcp_path = ROOT / ".github" / "workflows" / "publish-mcp.yml"
    doc = yaml.safe_load(mcp_path.read_text(encoding="utf-8"))

    steps = doc["jobs"]["publish-mcp"]["steps"]
    dl_step = next(st for st in steps if "mcp-publisher" in str(st.get("name") or "").lower())
    run_script = str(dl_step["run"])

    assert "linux_amd64)" in run_script
    assert "linux_arm64)" in run_script
    assert "d338561760933e87af6dfce4673b0b9e76d2bb7b954f8d090a9285a77a2d449c" in run_script
    assert "e51a5525015dafba9ec38a5a2efc624b9a224c0a5f6263332656b6e7ed53edf8" in run_script
    assert "*)" in run_script
    assert "exit 1" in run_script

    curl_pos = run_script.index("curl ")
    chk_pos = run_script.index("sha256sum -c -", curl_pos)
    tar_pos = run_script.index('tar -xzf "${archive}"', chk_pos)
    chmod_pos = run_script.index("chmod +x mcp-publisher", tar_pos)
    assert curl_pos < chk_pos < tar_pos < chmod_pos
    assert 'echo "${expected_sha256}  ${archive}" | sha256sum -c -' in run_script


def test_pytest_xdist_dev_only_and_ci_parallelization() -> None:
    req_dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    ci_raw = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    ci_doc = yaml.safe_load(ci_raw)

    assert re.search(r"(?m)^pytest-xdist>=3\.\d+\.\d+,<4\b", req_dev), req_dev
    assert "pytest-xdist" not in pyproject

    steps = ci_doc["jobs"]["test"]["steps"]
    pytest_step = next(st for st in steps if "pytest" in str(st.get("run") or ""))
    run_text = str(pytest_step["run"])
    assert "python -m pytest -q -n auto --dist worksteal" in run_text
    assert '"--dist", "worksteal"' in run_text

    # Verify macOS matrix sharding partitions 100% of test_*.py without overlap
    includes = ci_doc["jobs"]["test"]["strategy"]["matrix"]["include"]
    mac_shards = [row for row in includes if row.get("os") == "macos-latest"]
    assert len(mac_shards) == 3
    assert [row["shard_index"] for row in mac_shards] == [1, 2, 3]
    assert {row["shard_total"] for row in mac_shards} == {3}

    files = sorted((ROOT / "tests").glob("test_*.py"))
    weighted = sorted(
        ((sum(1 for _ in p.open("rb")), str(p.relative_to(ROOT))) for p in files),
        key=lambda item: (-item[0], item[1]),
    )
    bins: list[list[str]] = [[] for _ in range(3)]
    loads = [0] * 3
    for weight, rel in weighted:
        target = min(range(3), key=lambda idx: (loads[idx], idx))
        bins[target].append(rel)
        loads[target] += weight
    assert all(len(b) > 0 for b in bins)
    flat = [rel for b in bins for rel in b]
    assert len(flat) == len(set(flat)) == len(files)


def test_ci_docs_only_fast_lane_contract() -> None:
    ci_raw = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    ci_doc = yaml.safe_load(ci_raw)

    assert "classify" in ci_doc["jobs"]
    assert "docs-fast-lane" in ci_doc["jobs"]
    assert "test" in ci_doc["jobs"]

    assert ci_doc["jobs"]["docs-fast-lane"]["needs"] == "classify"
    assert ci_doc["jobs"]["docs-fast-lane"]["if"] == "needs.classify.outputs.docs_only == 'true'"
    assert ci_doc["jobs"]["test"]["needs"] == "classify"
    assert ci_doc["jobs"]["test"]["if"] == "needs.classify.outputs.docs_only != 'true'"

    fast_runs = "\n".join(str(st.get("run") or "") for st in ci_doc["jobs"]["docs-fast-lane"]["steps"])
    assert "scripts/check_cns_invariants.py" in fast_runs
    assert "tests/test_readme_and_quickstart.py" in fast_runs
    assert "validate --strict" in fast_runs
    assert "stale --strict" in fast_runs
    assert "check-rules --strict" in fast_runs

    # Verified by SwarmCNS remains unconditional on every push/PR to main
    proof_raw = (ROOT / ".github" / "workflows" / "cns-pr-proof.yml").read_text(encoding="utf-8")
    proof_doc = yaml.safe_load(proof_raw)
    proof_on = proof_doc.get("on") or proof_doc.get(True) or {}
    assert "push" in proof_on and "paths-ignore" not in (proof_on.get("push") or {})


def test_ci_docs_only_classifier_script_behavior(tmp_path: Path) -> None:
    ci_doc = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    classify_step = next(
        st for st in ci_doc["jobs"]["classify"]["steps"] if st.get("id") == "scope"
    )
    run_text = str(classify_step["run"])
    marker = "python3 - <<'PY'\n"
    assert marker in run_text
    py_body = run_text.split(marker, 1)[1].rsplit("\nPY", 1)[0]

    repo = tmp_path / "repo"
    repo.mkdir()

    def _git(*args: str) -> str:
        res = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
        return res.stdout.strip()

    _git("init", "-b", "main")
    _git("config", "user.name", "Test")
    _git("config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# Init\n", encoding="utf-8")
    _git("add", "README.md")
    _git("commit", "-m", "init")
    sha0 = _git("rev-parse", "HEAD")

    def _commit(rel_path: str, content: str, msg: str) -> str:
        target = repo / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        _git("add", rel_path)
        _git("commit", "-m", msg)
        return _git("rev-parse", "HEAD")

    def _classify(
        before: str,
        head: str,
        *,
        event: str = "push",
        force_full: str = "false",
        commit_msg: str = "",
        pr_title: str = "",
    ) -> str:
        out_file = tmp_path / f"gh_out_{head[:8]}_{event}_{force_full}.txt"
        out_file.write_text("", encoding="utf-8")
        env = dict(os.environ)
        env.update(
            {
                "GITHUB_OUTPUT": str(out_file),
                "EVENT_NAME": event,
                "BEFORE_SHA": before,
                "HEAD_SHA": head,
                "PR_BASE_SHA": before if event == "pull_request" else "",
                "PR_HEAD_SHA": head if event == "pull_request" else "",
                "PR_TITLE": pr_title,
                "FORCE_FULL": force_full,
                "COMMIT_MSG": commit_msg,
            }
        )
        res = subprocess.run([sys.executable, "-c", py_body], cwd=repo, env=env, capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
        return out_file.read_text(encoding="utf-8").strip()

    # 1. Pure docs change -> docs_only=true
    sha_doc = _commit("docs/INSTALLATION.md", "Install guide\n", "docs: update install guide")
    assert _classify(sha0, sha_doc) == "docs_only=true"

    # 2. Override via FORCE_FULL=true -> docs_only=false
    assert _classify(sha0, sha_doc, force_full="true") == "docs_only=false"

    # 3. workflow_dispatch -> fails closed to docs_only=false
    assert _classify(sha0, sha_doc, event="workflow_dispatch") == "docs_only=false"

    # 4. PR title [full-ci] -> docs_only=false
    assert _classify(sha0, sha_doc, event="pull_request", pr_title="docs: tweak [full-ci]") == "docs_only=false"

    # 5. Commit message [full-ci] inside range -> docs_only=false
    sha_full_tag = _commit("README.md", "# Updated\n", "docs: readme [full-ci]")
    assert _classify(sha_doc, sha_full_tag) == "docs_only=false"

    # 6. Non-doc file under docs/ (e.g. script/JSON) -> docs_only=false
    sha_doc_py = _commit("docs/helper.py", "print(1)\n", "docs: add helper script")
    assert _classify(sha_full_tag, sha_doc_py) == "docs_only=false"

    # 7. Code file outside docs/ -> docs_only=false
    sha_code = _commit("framework/epic.py", "# code\n", "feat: code change")
    assert _classify(sha_doc_py, sha_code) == "docs_only=false"


