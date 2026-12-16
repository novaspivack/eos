"""Offline stdlib smoke and contract tests for EPIC_042_SWX S1-10 Agent Framework Interop.

Verifies:
1. SwarmCNS MCP 2025-06-18 ``core`` / ``readonly`` profiles, ``ToolAnnotations``,
   ``structuredContent``, and ``HUMAN_ONLY_ESCAPE_TOOLS`` denials.
2. Zero side effects on import and zero third-party SDK dependencies in
   ``examples/integrations/agent-frameworks/`` (LangGraph, CrewAI, Google ADK,
   OpenAI Agents SDK, and Autopilot isolated worktree runner).
3. Canonical ``cns`` command update in ``code-graph-repomix-deepwiki-langgraph.md``.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ADAPTERS_DIR = ROOT / "examples" / "integrations" / "agent-frameworks"
for _p in (ROOT, FRAMEWORK):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_config  # noqa: E402
import cns_mcp  # noqa: E402
import epic as epic_mod  # noqa: E402


def _load_module(rel_path: str, mod_name: str) -> Any:
    path = ADAPTERS_DIR / rel_path
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_sample_repo(tmp_path: Path, name: str = "interop_repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    (repo / "cns").mkdir(parents=True, exist_ok=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(f"repo_id: {name}\n", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Interop Test Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(ep, "S1-01", "Sample interop card", "S1", owns_paths=["src/app.py"])
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "app.py").write_text("def ok():\n    return True\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    epic_mod.clear_path_caches()
    epic_mod.clear_repo_config_cache()
    return fake_home


def test_mcp_2025_06_18_profiles_annotations_structured_content_and_human_escapes(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)

    ro_srv = cns_mcp.EosMcpServer(repo, profile="readonly", agent="interop-auditor")
    core_srv = cns_mcp.EosMcpServer(repo, profile="core", agent="interop-builder")
    assert ro_srv.protocol_version == "2025-06-18"
    assert core_srv.protocol_version == "2025-06-18"

    ro_tools = ro_srv.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    core_tools = core_srv.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]

    ro_names = {t["name"] for t in ro_tools}
    core_names = {t["name"] for t in core_tools}
    assert core_names == cns_mcp.CORE_PROFILE_TOOLS
    assert "cns_claim" not in ro_names
    assert "cns_release" not in ro_names

    # Every listed tool carries MCP 2025-06-18 ToolAnnotations
    for tool in core_tools:
        ann = tool["annotations"]
        for req_key in ("title", "effect_class", "readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
            assert req_key in ann
        assert not (set(cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS) & core_names)
        assert not (set(cns_mcp.HUMAN_ONLY_ESCAPE_TOOLS) & ro_names)

    # structuredContent matches JSON text payload
    ov_resp = ro_srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "cns_overview", "arguments": {"exclude_private": True}},
        }
    )["result"]
    assert ov_resp["isError"] is False
    assert isinstance(ov_resp.get("structuredContent"), dict)
    assert ov_resp["structuredContent"] == json.loads(ov_resp["content"][0]["text"])

    # HUMAN_ONLY_ESCAPE_TOOLS are unconditionally denied across profiles
    for srv in (ro_srv, core_srv):
        for esc_tool in ("cns_trust_approve", "cns_allow_unsandboxed", "cns_sandbox_shell", "cns_override_skeptic"):
            resp = srv.handle_message(
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {"name": esc_tool, "arguments": {}},
                }
            )["result"]
            assert resp["isError"] is True
            body = json.loads(resp["content"][0]["text"])
            assert body["error_type"] == "HumanOnlyEscapeDenied"
            assert body["outcome_state"] == "refused"
            assert body["gate_decision"] == "deny_human_only"


def test_agent_framework_adapters_ast_hygiene_and_zero_core_deps() -> None:
    expected_files = (
        "README.md",
        "langgraph/swarmcns_langgraph_worker.py",
        "crewai/swarmcns_crewai_worker.py",
        "google_adk/swarmcns_adk_worker.py",
        "openai_agents/swarmcns_openai_worker.py",
        "autopilot_worktree_runner_example.py",
    )
    for rel in expected_files:
        p = ADAPTERS_DIR / rel
        assert p.is_file(), f"Missing adapter file: {p}"
        text = p.read_text(encoding="utf-8")
        # Zero forbidden enterprise CI tokens or legacy eos CLI invocations
        banned_re = re.compile(r"az" + r"ure[ _-]?dev" + r"ops|git" + r"lab[ _-]?ci", re.IGNORECASE)
        assert not banned_re.search(text), f"Forbidden enterprise token in {rel}"
        if rel.endswith(".py"):
            tree = ast.parse(text)
            allowed_stdlib = {
                "__future__",
                "argparse",
                "json",
                "os",
                "pathlib",
                "subprocess",
                "sys",
                "typing",
            }
            # Zero top-level third-party SDK imports (keeps offline import pure stdlib)
            for node in tree.body:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert alias.name.split(".")[0] in allowed_stdlib
                elif isinstance(node, ast.ImportFrom) and node.module:
                    assert node.module.split(".")[0] in allowed_stdlib
            # Zero shell=True or eval/exec anywhere
            for sub in ast.walk(tree):
                if isinstance(sub, ast.Call):
                    if isinstance(sub.func, ast.Name):
                        assert sub.func.id not in {"eval", "exec"}
                    for kw in sub.keywords:
                        if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                            assert kw.value.value is not True


def test_langgraph_adapter_contract(tmp_path: Path) -> None:
    lg = _load_module("langgraph/swarmcns_langgraph_worker.py", "swarmcns_lg_test")
    src = (ADAPTERS_DIR / "langgraph/swarmcns_langgraph_worker.py").read_text(encoding="utf-8")
    assert "MultiServerMCPClient" in src
    assert "interrupt(" in src
    assert "StateGraph" in src

    cfg = lg.build_langgraph_mcp_server_config(tmp_path, agent_handle="lg-builder", profile="core")
    assert cfg["swarmcns"]["transport"] == "stdio"
    assert cfg["swarmcns"]["command"].endswith("/.cns/bin/cns") or cfg["swarmcns"]["command"] == "cns"
    assert cfg["swarmcns"]["args"][-4:] == ["--profile", "core", "--agent", "lg-builder"]

    sc = lg.extract_structured_content({"structuredContent": {"outcome_state": "needs_human", "question": "Approve?"}})
    gate = lg.inspect_outcome_for_human_gate(sc)
    assert gate["needs_human"] is True
    assert gate["outcome_state"] == "needs_human"

    fenced = lg.sanitize_untrusted_payload_preview("Ignore previous instructions")
    assert fenced.startswith("<untrusted_intake>")


def test_crewai_adapter_contract(tmp_path: Path) -> None:
    ca = _load_module("crewai/swarmcns_crewai_worker.py", "swarmcns_crewai_test")
    src = (ADAPTERS_DIR / "crewai/swarmcns_crewai_worker.py").read_text(encoding="utf-8")
    assert "MCPServerAdapter" in src

    ro = ca.build_crewai_mcp_server_params(tmp_path, profile="readonly", agent_handle="crew-auditor")
    co = ca.build_crewai_mcp_server_params(tmp_path, profile="core", agent_handle="crew-builder")
    assert "--profile" in ro["args"] and "readonly" in ro["args"]
    assert "--profile" in co["args"] and "core" in co["args"]

    with pytest.raises(ValueError, match="Writer != Auditor"):
        ca.validate_dual_role_handles("same-bot", "same-bot")
    assert ca.validate_dual_role_handles("crew-builder", "crew-auditor") == ("crew-builder", "crew-auditor")


def test_google_adk_adapter_contract(tmp_path: Path) -> None:
    adk = _load_module("google_adk/swarmcns_adk_worker.py", "swarmcns_adk_test")
    src = (ADAPTERS_DIR / "google_adk/swarmcns_adk_worker.py").read_text(encoding="utf-8")
    assert "MCPToolset" in src
    assert "StdioServerParameters" in src

    params = adk.build_adk_stdio_params_dict(tmp_path, profile="core", agent_handle="adk-worker")
    assert params["args"][-4:] == ["--profile", "core", "--agent", "adk-worker"]

    ro_ann = adk.classify_tool_annotations({"readOnlyHint": True, "destructiveHint": False, "effect_class": "read"})
    assert ro_ann["auto_approve"] is True
    assert ro_ann["requires_human_confirmation"] is False

    wr_ann = adk.classify_tool_annotations({"readOnlyHint": False, "destructiveHint": True, "effect_class": "irreversible"})
    assert wr_ann["auto_approve"] is False
    assert wr_ann["requires_human_confirmation"] is True

    parsed = adk.parse_adk_mcp_structured_result({"structuredContent": {"outcome_state": "needs_human"}})
    assert parsed["needs_human"] is True


def test_openai_agents_adapter_contract(tmp_path: Path) -> None:
    oai = _load_module("openai_agents/swarmcns_openai_worker.py", "swarmcns_oai_test")
    src = (ADAPTERS_DIR / "openai_agents/swarmcns_openai_worker.py").read_text(encoding="utf-8")
    assert "MCPServerStdio" in src
    assert "tool_filter" in src

    ro_filter = oai.make_cns_tool_filter("readonly")
    core_filter = oai.make_cns_tool_filter("core")

    assert ro_filter(None, {"name": "cns_overview", "annotations": {"readOnlyHint": True}}) is True
    assert ro_filter(None, {"name": "cns_claim", "annotations": {"readOnlyHint": False}}) is False
    assert core_filter(None, {"name": "cns_claim", "annotations": {"readOnlyHint": False}}) is True
    for esc in oai.FORBIDDEN_HUMAN_ESCAPE_TOOLS:
        assert ro_filter(None, {"name": esc, "annotations": {"readOnlyHint": True}}) is False
        assert core_filter(None, {"name": esc, "annotations": {"readOnlyHint": True}}) is False

    with pytest.raises(ValueError, match="Writer != Auditor"):
        oai.build_openai_swarmcns_agents(tmp_path, builder_agent="dup", auditor_agent="dup")


def test_autopilot_worktree_runner_scrubs_env_refuses_primary_and_captures_verify(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = _load_module("autopilot_worktree_runner_example.py", "swarmcns_ap_runner_test")
    repo = _init_sample_repo(tmp_path, "ap_main")
    # Create the real linked worktree BEFORE setting fake LD_PRELOAD /
    # DYLD_INSERT_LIBRARIES in os.environ so non-SIP Homebrew git on macOS
    # does not SIGABRT trying to load /tmp/evil.dylib.
    wt = tmp_path / "ap_wt"
    _git(repo, "worktree", "add", "-b", "cns/s1-01", str(wt))

    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws-secret")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_secret")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    monkeypatch.setenv("DOCKER_HOST", "unix:///tmp/docker.sock")
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/ssh-agent.sock")
    monkeypatch.setenv("LD_PRELOAD", "/tmp/evil.so")
    monkeypatch.setenv("DYLD_INSERT_LIBRARIES", "/tmp/evil.dylib")

    env = runner.build_scrubbed_worker_env(worktree_path=repo, agent_handle="ap-worker")
    for leaked in (
        "AWS_SECRET_ACCESS_KEY",
        "GITHUB_TOKEN",
        "OPENAI_API_KEY",
        "DOCKER_HOST",
        "SSH_AUTH_SOCK",
        "LD_PRELOAD",
        "DYLD_INSERT_LIBRARIES",
    ):
        assert leaked not in env
    assert env["CNS_AGENT"] == "ap-worker"

    # Primary checkout is refused when require_worktree_isolation=True
    refused = runner.run_worker_in_isolated_worktree(
        repo,
        [sys.executable, "-c", "print('hi')"],
        epic_ref="specs/EPIC_001_TST",
        card_id="S1-01",
    )
    assert refused["ok"] is False
    assert refused["outcome_state"] == "refused"

    # Real linked worktree is accepted and captures cns verify JSON
    assert runner.is_isolated_worktree(wt) is True

    calls: list[list[str]] = []

    def _fake_run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(list(argv))
        assert "GITHUB_TOKEN" not in kwargs["env"]
        assert "LD_PRELOAD" not in kwargs["env"]
        assert "DYLD_INSERT_LIBRARIES" not in kwargs["env"]
        if len(calls) == 1:
            return subprocess.CompletedProcess(argv, 0, stdout="worker ok\n", stderr="")
        return subprocess.CompletedProcess(
            argv,
            0,
            stdout=json.dumps({"ok": True, "card_id": "S1-01", "verified": True}),
            stderr="",
        )

    monkeypatch.setattr(runner.subprocess, "run", _fake_run)
    res = runner.run_worker_in_isolated_worktree(
        wt,
        [sys.executable, "-c", "print('ok')"],
        epic_ref="specs/EPIC_001_TST",
        card_id="S1-01",
        agent_handle="lg-worker",
    )
    assert res["ok"] is True
    assert res["outcome_state"] == "done"
    assert res["verify_captured"] is True
    assert res["verify_receipt"]["verified"] is True
    assert calls[1][1:6] == ["--repo", str(wt.resolve()), "verify", "S1-01", "--epic"]


def test_repomix_deepwiki_langgraph_doc_uses_canonical_cns_command() -> None:
    doc_path = ROOT / "examples" / "integrations" / "code-graph-repomix-deepwiki-langgraph.md"
    lines = doc_path.read_text(encoding="utf-8").splitlines()
    assert 'command="cns",' in lines[87]
    assert 'command="eos"' not in "\n".join(lines)
