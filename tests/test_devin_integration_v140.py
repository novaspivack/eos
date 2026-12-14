"""Tests for Cognition Devin integration (S1-03): sandbox hints, MCP preset, docs, and demo."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_cns_invariants  # noqa: E402
import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_mcp  # noqa: E402
import cns_sandbox  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402

DEVIN_ENV_VARS = ("DEVIN_SESSION_ID", "DEVIN_WORKSPACE", "DEVIN_ENV", "COGNITION_DEVIN")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    for k in (*DEVIN_ENV_VARS, "CODESPACES", "CURSOR_AGENT", "GROK_BUILD", "CODEX_SANDBOX", "OPENAI_CODEX"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _make_repo(tmp_path: Path, name: str = "devin_repo", *, multi_user_collab: bool = False) -> tuple[Path, epic_mod.Epic]:
    repo = tmp_path / name
    (repo / "app").mkdir(parents=True, exist_ok=True)
    (repo / "app" / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Alice Leader")
    _git(repo, "config", "user.email", "alice@example.com")
    install_mod.install(repo)

    if multi_user_collab:
        (repo / "cns" / "cns_repo_config.yaml").write_text(
            "\n".join([
                f"repo_id: {name}",
                "approval_authority: Alice Leader",
                "push_policy: no_push",
                "worktree:",
                "  enabled: false",
                "validate:",
                "  worktree_check: false",
                "team:",
                "  mode: multi_user",
                "  leader: alice",
                "  members:",
                "    - uid: alice",
                "      handle: alice",
                "      role: leader",
                "      git_emails: [alice@example.com]",
                "    - uid: devin-bot",
                "      handle: devin-bot",
                "      role: member",
                "      git_emails: [devin@example.com]",
                "",
            ]),
            encoding="utf-8",
        )
        _git(repo, "config", "user.name", "Devin Bot")
        _git(repo, "config", "user.email", "devin@example.com")
        cns_trust.update_local_trust_policy(repo, joined_multi_user=True, require_sandbox=True)

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Devin Test Epic", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Test Devin sandbox and MCP",
        "S1",
        scope="Verify sandbox behavior.",
        status="todo",
        owns_paths=["app/core.py"],
        created_by="devin-bot" if multi_user_collab else "alice",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: init test repo")
    return repo, ep


@pytest.mark.parametrize("env_key", DEVIN_ENV_VARS)
def test_devin_cloud_hint_detected_only_when_kernel_sandboxed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, env_key: str
) -> None:
    repo, _ = _make_repo(tmp_path, name=f"sb_{env_key.lower()}")
    monkeypatch.setenv(env_key, "devin-active-123")

    # 1. Bare metal (detect_sandbox_environment returns is_sandboxed=False) -> hints MUST stay empty
    monkeypatch.setattr(
        cns_trust,
        "detect_sandbox_environment",
        lambda: {"is_sandboxed": False, "platform": "darwin", "reasons": []},
    )
    bare_status = cns_sandbox.sandbox_status(repo)
    assert bare_status["is_sandboxed"] is False
    assert bare_status["cloud_agent_hints"] == []

    # 2. Kernel-verified container -> surfaces deduplicated "devin-cloud"
    monkeypatch.setattr(
        cns_trust,
        "detect_sandbox_environment",
        lambda: {
            "is_sandboxed": True,
            "platform": "linux",
            "reasons": ["root-owned /.eos-sandbox-verified marker"],
        },
    )
    sb_status = cns_sandbox.sandbox_status(repo)
    assert sb_status["is_sandboxed"] is True
    assert sb_status["cloud_agent_hints"] == ["devin-cloud"]


def test_devin_cloud_hint_ignores_falsy_values_and_deduplicates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ = _make_repo(tmp_path, name="sb_falsy")
    monkeypatch.setattr(
        cns_trust,
        "detect_sandbox_environment",
        lambda: {"is_sandboxed": True, "platform": "linux", "reasons": ["root-owned /.dockerenv"]},
    )
    for idx, falsy in enumerate(("0", "false", "no", "  ")):
        monkeypatch.setenv(DEVIN_ENV_VARS[idx], falsy)
    assert cns_sandbox.sandbox_status(repo)["cloud_agent_hints"] == []

    for env_key in DEVIN_ENV_VARS:
        monkeypatch.setenv(env_key, "1")
    hints = cns_sandbox.sandbox_status(repo)["cloud_agent_hints"]
    assert hints == ["devin-cloud"]


def test_spoofed_devin_env_vars_cannot_bypass_sandbox_required_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Anti-spoofing invariant: DEVIN_SESSION_ID etc. on bare metal MUST still raise SandboxRequiredError."""
    repo, ep = _make_repo(tmp_path, name="spoof_guard", multi_user_collab=True)
    for env_key in DEVIN_ENV_VARS:
        monkeypatch.setenv(env_key, "spoofed-devin-1")

    monkeypatch.setattr(
        cns_trust,
        "detect_sandbox_environment",
        lambda: {"is_sandboxed": False, "platform": "darwin", "reasons": []},
    )
    with pytest.raises(cns_trust.SandboxRequiredError):
        epic_mod.claim_card(
            ep,
            "S1-01",
            agent="devin-cloud-1",
            session_tool="devin",
            accept_remote_card=True,
        )


def test_devin_mcp_client_preset_across_all_profiles_and_never_writes_mcp_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "devin" in cns_mcp.VALID_MCP_CLIENTS
    repo, _ = _make_repo(tmp_path, name="mcp_devin_repo")
    assert not (repo / ".mcp.json").exists()

    # 1. Local fallback (no ~/.eos/bin/eos) across readonly, cos, full
    for profile in ("readonly", "cos", "full"):
        cfg = cns_mcp.build_mcp_client_config(
            repo,
            profile=profile,
            client="devin",
            agent=f"devin-{profile}",
        )
        entry = cfg["mcpServers"]["swarmcns"]
        assert entry["type"] == "stdio"
        assert entry["command"] == "python3"
        assert Path(entry["args"][0]).resolve() == (FRAMEWORK / "epic.py").resolve()
        assert entry["args"][1:] == [
            "--repo",
            str(repo.resolve()),
            "mcp",
            "serve",
            "--profile",
            profile,
            "--agent",
            f"devin-{profile}",
        ]

        rc = epic_mod.main([
            "mcp",
            "config",
            "--repo",
            str(repo),
            "--profile",
            profile,
            "--client",
            "devin",
            "--agent",
            f"devin-{profile}",
        ])
        assert rc == 0
        cli_cfg = json.loads(capsys.readouterr().out)
        assert cli_cfg == cfg
        assert not (repo / ".mcp.json").exists()
        assert not (repo / ".cursor" / "mcp.json").exists()

    # 2. With global ~/.eos/bin/eos launcher installed -> prefers global binary
    global_bin = cns_trust.global_eos_home() / "bin" / "eos"
    global_bin.parent.mkdir(parents=True, exist_ok=True)
    global_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    rc_global = epic_mod.main([
        "mcp",
        "config",
        "--repo",
        str(repo),
        "--profile",
        "cos",
        "--client",
        "devin",
    ])
    assert rc_global == 0
    cfg_global = json.loads(capsys.readouterr().out)
    assert Path(cfg_global["mcpServers"]["swarmcns"]["command"]).resolve() == global_bin.resolve()
    assert cfg_global["mcpServers"]["swarmcns"]["type"] == "stdio"
    assert not (repo / ".mcp.json").exists()


def _strip_inline_md(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = text.replace("`", "")
    text = re.sub(r"[*_~]+", "", text)
    return text.strip()


def _github_slug(heading: str, seen: dict[str, int]) -> str:
    plain = _strip_inline_md(heading).lower()
    cleaned = "".join(ch for ch in plain if ch.isalnum() or ch in (" ", "-", "_"))
    base = cleaned.replace(" ", "-")
    cnt = seen.get(base, 0)
    seen[base] = cnt + 1
    return base if cnt == 0 else f"{base}-{cnt}"


def test_devin_integration_doc_structure_links_hygiene_and_cli_parsing() -> None:
    doc_path = ROOT / "examples" / "integrations" / "devin-cns-integration.md"
    assert doc_path.is_file()
    text = doc_path.read_text(encoding="utf-8")

    # 1. Required technical content & sections
    for required_needle in (
        "16 KiB",
        "AGENTS.md",
        ".agents/skills/cns-workflow/SKILL.md",
        "Devin Playbook",
        "max_tokens",
        "max_cost_usd",
        "max_wall_minutes",
        "retry_loop_threshold",
        "board read",
        "pause_epoch",
        "--client devin",
        "api.devin.ai/v3",
        "mcp.devin.ai/mcp",
        "flock",
        "refs/eos/users/",
        "devin_cross_agent_demo.py",
        "SandboxRequiredError",
    ):
        assert required_needle in text, f"Devin integration guide missing {required_needle!r}"

    # 2. Zero secret/local-path/internal-ID leaks
    for lineno, line in enumerate(text.splitlines(), 1):
        for label, pat in check_cns_invariants.SECRET_PATTERNS:
            assert not pat.search(line), f"devin-cns-integration.md:{lineno} matched {label}"
        assert "EPIC_020_GRD" not in line and "IDE-14" not in line

    # 3. TOC anchors & relative links resolve cleanly, balanced fences
    headings: list[tuple[int, str, str]] = []
    seen: dict[str, int] = {}
    in_fence = False
    fence_tok = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            tok = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_tok = tok
            elif fence_tok == tok:
                in_fence = False
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", line)
        if m:
            title = m.group(2).strip()
            headings.append((len(m.group(1)), title, _github_slug(title, seen)))
    assert not in_fence, "Unclosed fenced code block in devin-cns-integration.md"

    slugs = {s for _, _, s in headings}
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        scrubbed = re.sub(r"`[^`]*`", "", line)
        for _lbl, target in re.findall(r"\[([^\]]*)\]\(([^)\s]+)\)", scrubbed):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                assert target[1:] in slugs, f"Broken internal anchor {target!r} in devin-cns-integration.md"
            else:
                rel_part = target.split("#", 1)[0]
                assert (doc_path.parent / rel_part).exists(), f"Broken relative link {target!r}"

    # 4. Every fenced epic.py / ~/.eos/bin/eos command parses cleanly against epic.build_parser()
    parser = epic_mod.build_parser()
    parsed_cmds = 0
    in_fence = False
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        stripped = raw_line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence:
            continue
        m = re.match(r"^(?:python3?\s+(?:\S*/)?epic\.py|~/.eos/bin/eos)\s+(.*)$", stripped)
        if not m:
            continue
        argv = shlex.split(m.group(1))
        try:
            parser.parse_args(argv)
        except SystemExit as exc:
            raise AssertionError(f"devin-cns-integration.md:{lineno} failed argparse ({exc}): {m.group(1)!r}") from exc
        parsed_cmds += 1
    assert parsed_cmds >= 15


def test_devin_cross_agent_demo_end_to_end_json() -> None:
    demo_script = ROOT / "examples" / "collision-lab" / "devin_cross_agent_demo.py"
    assert demo_script.is_file()

    env = dict(os.environ)
    extra_paths = [str(FRAMEWORK), str(Path(yaml.__file__).resolve().parent.parent)]
    if env.get("PYTHONPATH"):
        extra_paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(extra_paths)

    proc = subprocess.run(
        [sys.executable, str(demo_script), "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, f"Demo failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    payload: dict[str, Any] = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["invariant_violations"] == []
    assert payload["devin_cloud_hints"]["containerized"] == ["devin-cloud"]
    assert payload["devin_cloud_hints"]["bare_metal_unsandboxed"] == []
    assert payload["overlap_refusal"]["verified"] is True
    assert payload["overlap_refusal"]["conflicting_path"] == "app/auth.py"
    assert payload["claim_epoch_fencing"]["verified"] is True
    assert payload["presence_tools"] == {
        "antigravity-coord": "antigravity",
        "claude-code-1": "claude-code",
        "devin-cloud-1": "devin",
    }
    assert sorted(payload["synced_user_refs"]) == [
        "refs/eos/users/alice",
        "refs/eos/users/claude-dev",
        "refs/eos/users/devin-bot",
    ]
    assert payload["stale_evidence_count"] == 0
    for cid in ("S1-01", "S1-02", "S1-03"):
        rec = payload["receipts"][cid]
        assert rec["exit_code"] == 0
        assert str(rec["sha256"]).startswith("sha256:")
        assert len(str(rec["sha256"]).split(":", 1)[1]) == 64
