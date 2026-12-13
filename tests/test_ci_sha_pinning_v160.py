"""Tests for v1.6.0 CI supply-chain SHA pinning, checksum verification, and pytest-xdist parallelization."""
from __future__ import annotations

import re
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
    assert "python -m pytest -q -n auto --dist loadfile" in str(pytest_step["run"])
