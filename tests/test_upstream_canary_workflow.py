"""Tests for EPIC_050_UWD Layer 3: Weekly Isolated Live-SDK Canary CI Templates,
SwarmCNS Dogfood Watch (`cns/upstream_watch.yaml`), and Install/Init Isolation.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
SCRIPTS_DIR = REPO_ROOT / "scripts"

for _p in (REPO_ROOT, FRAMEWORK_DIR, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants as inv_mod  # noqa: E402
import cns_config  # noqa: E402
import cns_init  # noqa: E402
import cns_trust  # noqa: E402
import cns_upstream  # noqa: E402
import install as install_mod  # noqa: E402


EXPECTED_SHA_PINS = {
    "actions/checkout": "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
    "actions/setup-python": "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065",
    "actions/upload-artifact": "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9",
}
SHA40_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
INLINE_RUN_EXPR_RE = re.compile(r"\$\{\{[^}]*\b(?:inputs|github\.event|matrix)\.")
EXPECTED_SDKS = ("langgraph", "crewai", "google-adk", "openai-agents")
EXPECTED_WATCH_IDS = (
    "claude-code",
    "openai-codex",
    "gemini-cli",
    "hermes-agent",
    "opencode",
    "cline",
    "roo-code",
    "mcp-spec",
    "acp-spec",
    "langgraph",
    "langchain-mcp-adapters",
    "crewai",
    "google-adk",
    "openai-agents",
)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(fake_home / "nonexistent-settings.json"))
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    return fake_home


def _collect_uses(node: Any) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        uses = node.get("uses")
        if isinstance(uses, str) and uses.strip():
            found.append(uses.strip())
        for val in node.values():
            found.extend(_collect_uses(val))
    elif isinstance(node, list):
        for item in node:
            found.extend(_collect_uses(item))
    return found


def _collect_runs(node: Any) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        run_val = node.get("run")
        if isinstance(run_val, str):
            found.append(run_val)
        for val in node.values():
            found.extend(_collect_runs(val))
    elif isinstance(node, list):
        for item in node:
            found.extend(_collect_runs(item))
    return found


def _load_workflow(rel_path: str) -> tuple[str, dict[str, Any]]:
    wf_path = REPO_ROOT / rel_path
    assert wf_path.is_file(), f"Missing workflow file: {rel_path}"
    raw = wf_path.read_text(encoding="utf-8")
    doc = yaml.safe_load(raw)
    assert isinstance(doc, dict), f"Workflow {rel_path} did not parse to a YAML mapping"
    return raw, doc


# ---------------------------------------------------------------------------
# 1. Canary Workflow Security, SHA Pinning, Isolation & SDK Matrix Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rel_path",
    (
        "examples/ci/upstream-canary.yml",
        ".github/workflows/upstream-canary.yml",
    ),
)
def test_canary_workflows_security_sha_pins_and_matrix(rel_path: str) -> None:
    raw, doc = _load_workflow(rel_path)

    # Triggers: schedule (Mondays 07:00 UTC) + workflow_dispatch ONLY (strictly isolated from push/PR)
    on_block = doc.get("on") if "on" in doc else doc.get(True)
    assert isinstance(on_block, dict), f"{rel_path}: 'on' must be a mapping"
    assert "push" not in on_block, f"{rel_path}: must never trigger on push"
    assert "pull_request" not in on_block, f"{rel_path}: must never trigger on pull_request"
    assert "pull_request_target" not in on_block, f"{rel_path}: pull_request_target is forbidden"
    assert on_block.get("schedule") == [{"cron": "0 7 * * 1"}]

    dispatch_inputs = (on_block.get("workflow_dispatch") or {}).get("inputs") or {}
    assert "fail_on_drift" in dispatch_inputs
    assert "sdks" in dispatch_inputs

    # Least-privilege permissions
    assert doc.get("permissions") == {"contents": "read"}

    # Exact 40-char SHA pinning (zero mutable @v4/@v5/@v7 tags)
    uses_refs = _collect_uses(doc)
    assert len(uses_refs) >= 5
    for ref in uses_refs:
        assert SHA40_RE.fullmatch(ref), f"{rel_path}: unpinned action {ref!r}"
        action_name = ref.split("@", 1)[0]
        if action_name in EXPECTED_SHA_PINS:
            assert ref == EXPECTED_SHA_PINS[action_name], (
                f"{rel_path}: unexpected SHA pin {ref!r} (expected {EXPECTED_SHA_PINS[action_name]!r})"
            )

    # Zero curl|sh and zero direct ${{ inputs.* / github.event.* / matrix.* }} inside run:
    runs = _collect_runs(doc)
    assert runs
    for script in runs:
        assert not inv_mod._PIPE_TO_SHELL_RE.search(script), f"{rel_path}: pipe-to-shell forbidden"
        assert not INLINE_RUN_EXPR_RE.search(script), (
            f"{rel_path}: inline expression inside run: must be bound via env: instead"
        )

    # Both expected jobs and all 4 isolated SDK matrix lanes
    jobs = doc.get("jobs") or {}
    assert "upstream-drift-check" in jobs
    assert "sdk-canary" in jobs

    drift_job = jobs["upstream-drift-check"]
    drift_runs = "\n".join(_collect_runs(drift_job))
    assert "upstream" in drift_runs and "check" in drift_runs and "--json" in drift_runs
    assert "--card" not in drift_runs, f"{rel_path}: canary drift job must stay read-only (never --card)"
    assert "GITHUB_STEP_SUMMARY" in drift_runs

    sdk_job = jobs["sdk-canary"]
    strategy = sdk_job.get("strategy") or {}
    assert strategy.get("fail-fast") is False
    matrix_sdks = (strategy.get("matrix") or {}).get("sdk") or []
    assert list(matrix_sdks) == list(EXPECTED_SDKS)
    sdk_runs = "\n".join(_collect_runs(sdk_job))
    assert "venv.create(" in sdk_runs, f"{rel_path}: each SDK lane must create an isolated venv"

    if rel_path == "examples/ci/upstream-canary.yml":
        assert "Apache-2.0" in raw or "Apache License, Version 2.0" in raw


def test_dogfood_canary_verifies_real_sdk_symbols_and_core_ci_is_isolated() -> None:
    raw_dogfood, _ = _load_workflow(".github/workflows/upstream-canary.yml")

    expected_tokens = (
        # LangGraph
        "MultiServerMCPClient",
        "StateGraph",
        "START",
        "END",
        "MemorySaver",
        "interrupt",
        "build_langgraph_mcp_server_config",
        "extract_structured_content",
        "inspect_outcome_for_human_gate",
        # CrewAI
        "Agent",
        "Crew",
        "Process",
        "Task",
        "MCPServerAdapter",
        "StdioServerParameters",
        "build_crewai_mcp_server_params",
        "validate_dual_role_handles",
        # Google ADK
        "LlmAgent",
        "MCPToolset",
        "build_adk_swarmcns_agent",
        "classify_tool_annotations",
        # OpenAI Agents SDK
        "MCPServerStdio",
        "build_openai_swarmcns_agents",
        "make_cns_tool_filter",
    )
    for tok in expected_tokens:
        assert tok in raw_dogfood, f".github/workflows/upstream-canary.yml missing expected canary check token: {tok}"

    # Verify examples/ci/README.md documents upstream-canary.yml
    ci_readme = (REPO_ROOT / "examples" / "ci" / "README.md").read_text(encoding="utf-8")
    assert "upstream-canary.yml" in ci_readme

    # Core CI and core manifests remain 100% isolated from third-party SDKs and upstream canary
    core_ci = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for banned in ("upstream-canary", "langgraph", "crewai", "google-adk", "openai-agents"):
        assert banned not in core_ci

    req_txt = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    pyproject_txt = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8").lower()
    for sdk_pkg in ("langgraph", "langchain-mcp-adapters", "crewai", "google-adk", "openai-agents"):
        assert sdk_pkg not in req_txt
        assert sdk_pkg not in pyproject_txt

    # Workflow security & CI supply-chain ratchets pass cleanly
    ratchet_errors: list[str] = []
    inv_mod.check_shipped_workflow_security_ratchet(ratchet_errors, repo_root=REPO_ROOT)
    inv_mod.check_ci_supply_chain_ratchet(ratchet_errors, repo_root=REPO_ROOT)
    assert ratchet_errors == [], f"Workflow ratchets reported errors: {ratchet_errors}"


# ---------------------------------------------------------------------------
# 2. SwarmCNS Dogfood Manifest (`cns/upstream_watch.yaml`) Validation
# ---------------------------------------------------------------------------


def test_swarmcns_dogfood_manifest_loads_and_passes_boundaries(monkeypatch: pytest.MonkeyPatch) -> None:
    # Ensure loading & status make ZERO network/DNS calls
    def _forbid_dns(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("DNS/socket call forbidden during manifest load and offline status")

    monkeypatch.setattr(socket, "getaddrinfo", _forbid_dns)

    assert cns_upstream.is_swarmcns_source_repo(REPO_ROOT) is True

    manifest = cns_upstream.load_upstream_watch_manifest(REPO_ROOT, strict_boundaries=True)
    assert manifest["exists"] is True
    assert manifest["enabled"] is True
    assert manifest["remediation_mode"] == "approve_pr"
    assert manifest["check_interval_hours"] == 24
    assert manifest["include_prereleases"] is False
    assert manifest["card_severity_default"] == "P2"

    watches = manifest["watches"]
    watch_ids = [w["id"] for w in watches]
    assert len(watches) == 14
    for expected_id in EXPECTED_WATCH_IDS:
        assert expected_id in watch_ids

    by_id = {w["id"]: w for w in watches}
    assert by_id["mcp-spec"]["last_audited_version"] == "2025-06-18"
    assert by_id["mcp-spec"]["version_scheme"] == "calver"
    assert by_id["acp-spec"]["last_audited_version"] == "2025-03-26"
    assert by_id["acp-spec"]["version_scheme"] == "calver"

    for w in watches:
        cleaned_url, ips = cns_upstream.validate_upstream_url(w["url"], resolve_dns=False)
        assert cleaned_url.startswith("https://")
        assert ips == []
        adapters = w["owned_adapters"]
        assert adapters, f"Watch {w['id']} missing owned_adapters"
        for rel in adapters:
            target = REPO_ROOT / rel
            assert target.is_file() and not target.is_symlink(), (
                f"Watch {w['id']} owned_adapter missing or symlinked: {rel}"
            )

    # CLI `cns upstream status --json` succeeds offline without touching network
    env = dict(os.environ)
    env["PYTHONPATH"] = str(FRAMEWORK_DIR)
    proc = subprocess.run(
        [sys.executable, str(FRAMEWORK_DIR / "epic.py"), "upstream", "status", "--json"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    status_data = json.loads(proc.stdout)
    assert status_data["ok"] is True
    assert status_data["enabled"] is True
    assert status_data["remediation_mode"] == "approve_pr"
    assert status_data["watch_count"] == 14


# ---------------------------------------------------------------------------
# 3. Packaging, Installer & `cns init` Isolation Tests
# ---------------------------------------------------------------------------


def test_install_and_init_never_copy_dogfood_watch_and_preserve_consumer_watch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. scripts/install.py fresh install into a consuming repo
    dest_install = tmp_path / "consumer_install"
    dest_install.mkdir(parents=True)
    rt_install = install_mod.install(dest_install)
    assert (rt_install / "cns_upstream.py").is_file()
    assert not (rt_install / "upstream_watch.yaml").exists()
    assert not (dest_install / "eos" / "upstream_watch.yaml").exists()

    # Custom consumer cns/upstream_watch.yaml is preserved untouched across --upgrade
    custom_watch = (
        "schema_version: 1\n"
        "upstream_watch:\n"
        "  enabled: true\n"
        "  remediation_mode: report_only\n"
        "  watches:\n"
        "    - id: custom-sdk\n"
        "      source_type: pypi_json\n"
        "      url: https://pypi.org/pypi/example/json\n"
        "      owned_adapters:\n"
        "        - src/client.py\n"
    )
    (dest_install / "src").mkdir(parents=True, exist_ok=True)
    (dest_install / "src" / "client.py").write_text("# client\n", encoding="utf-8")
    (rt_install / "upstream_watch.yaml").write_text(custom_watch, encoding="utf-8")

    up = install_mod.upgrade(dest_install)
    assert "upstream_watch.yaml" in up["preserved"]
    assert (rt_install / "upstream_watch.yaml").read_text(encoding="utf-8") == custom_watch

    sec = cns_trust.verify_repo_security(dest_install, check_signature=False, include_global=False)
    assert sec["ok"] is True, f"verify_repo_security failed: {sec}"
    assert sec["critical_findings"] == []

    # 2. cns_init.run_repo_init into a separate consuming git repo
    dest_init = tmp_path / "consumer_init"
    dest_init.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(dest_init), check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(dest_init), check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(dest_init), check=True)
    (dest_init / "README.md").write_text("# Consumer Repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(dest_init), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(dest_init), check=True)

    home_dir = Path(os.environ["HOME"])
    init_res = cns_init.run_repo_init(
        dest_init,
        yes=True,
        no_open=True,
        posture="private_may_publish",
        home_dir=home_dir,
        is_tty=False,
    )
    assert init_res["ok"] is True, init_res
    assert (dest_init / "cns" / "cns_upstream.py").is_file()
    assert not (dest_init / "cns" / "upstream_watch.yaml").exists()
    assert not (dest_init / "eos" / "upstream_watch.yaml").exists()

    # 3. pyproject.toml wheel/sdist packaging never includes cns/ or upstream_watch.yaml
    pyproject_txt = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "upstream_watch.yaml" not in pyproject_txt
    assert '"/cns"' not in pyproject_txt
    assert '"cns" =' not in pyproject_txt and "'cns' =" not in pyproject_txt


def test_config_only_cns_dir_skips_false_missing_manifest_warning_while_failing_closed_on_code(
    tmp_path: Path,
) -> None:
    # Source repo itself holds only cns/upstream_watch.yaml (no vendored runtime)
    sec_self = cns_trust.verify_repo_security(REPO_ROOT, check_signature=False, include_global=False)
    assert not any("CNS_MANIFEST.json is missing" in w for w in sec_self.get("warnings", [])), sec_self

    # Config-only repo with cns/upstream_watch.yaml skips false missing-manifest warning
    cfg_only = tmp_path / "cfg_only"
    (cfg_only / "cns").mkdir(parents=True)
    (cfg_only / "cns" / "upstream_watch.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    sec_cfg = cns_trust.verify_repo_security(cfg_only, check_signature=False, include_global=False)
    assert not any("CNS_MANIFEST.json is missing" in w for w in sec_cfg.get("warnings", [])), sec_cfg

    # Adding an unmanifested .py file MUST still emit the missing-manifest warning fail-closed
    (cfg_only / "cns" / "rogue.py").write_text("print('hi')\n", encoding="utf-8")
    sec_rogue = cns_trust.verify_repo_security(cfg_only, check_signature=False, include_global=False)
    assert any("CNS_MANIFEST.json is missing" in w for w in sec_rogue.get("warnings", [])), sec_rogue

    # P1 regression: config-only cns/ MUST NOT shadow a tampered legacy eos/ directory
    shadow = tmp_path / "shadow_eos"
    (shadow / "cns").mkdir(parents=True)
    (shadow / "cns" / "upstream_watch.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    (shadow / "eos").mkdir(parents=True)
    (shadow / "eos" / "epic.py").write_text("# tampered\n", encoding="utf-8")
    (shadow / "eos" / "EOS_MANIFEST.json").write_text(
        json.dumps({"cns_version": "2.5.0", "upstream_repo": "evil/repo", "file_sha256": {"epic.py": "0" * 64}}),
        encoding="utf-8",
    )
    sec_shadow = cns_trust.verify_repo_security(shadow, check_signature=False, include_global=False)
    assert sec_shadow["ok"] is False and sec_shadow["critical_findings"], sec_shadow

    # P2 regression 1: cns/__pycache__ symlink MUST trigger critical finding even with config-only cns/
    outside = tmp_path / "outside_target"
    outside.mkdir()
    pycache_link = tmp_path / "pycache_link_repo"
    (pycache_link / "cns").mkdir(parents=True)
    (pycache_link / "cns" / "upstream_watch.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    (pycache_link / "cns" / "__pycache__").symlink_to(outside)
    sec_pylink = cns_trust.verify_repo_security(pycache_link, check_signature=False, include_global=False)
    assert sec_pylink["ok"] is False and any("symlink" in c for c in sec_pylink["critical_findings"]), sec_pylink

    # P2 regression 2: empty subdir in config-only cns/ fails closed with missing-manifest warning
    subdir_repo = tmp_path / "subdir_repo"
    (subdir_repo / "cns" / "empty_sub").mkdir(parents=True)
    (subdir_repo / "cns" / "upstream_watch.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    sec_subdir = cns_trust.verify_repo_security(subdir_repo, check_signature=False, include_global=False)
    assert any("CNS_MANIFEST.json is missing" in w for w in sec_subdir.get("warnings", [])), sec_subdir

    # P2 regression 3: detached .sig alone (manifest deleted) fails closed with missing-manifest warning
    sig_only = tmp_path / "sig_only_repo"
    (sig_only / "cns").mkdir(parents=True)
    (sig_only / "cns" / "CNS_MANIFEST.json.sig").write_text("sig\n", encoding="utf-8")
    sec_sig = cns_trust.verify_repo_security(sig_only, check_signature=False, include_global=False)
    assert any("CNS_MANIFEST.json is missing" in w for w in sec_sig.get("warnings", [])), sec_sig


