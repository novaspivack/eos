"""Tests for SwarmCNS native OpenCode TypeScript lifecycle hooks plugin (S1-01)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = ROOT / "framework"
SCRIPTS_DIR = ROOT / "scripts"
for _p in (str(FRAMEWORK_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_doctor  # noqa: E402
import cns_trust  # noqa: E402
import cns_version  # noqa: E402
import install_global  # noqa: E402
import install_plugin  # noqa: E402


OPENCODE_PLUGIN_SRC = ROOT / "plugins" / "opencode-swarmcns" / "cns.ts"


def _run_node_plugin_harness(script_body: str, *, cwd: Path) -> dict:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed in PATH")
    res = subprocess.run(
        [node_bin, "--input-type=module", "-e", script_body],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert res.returncode == 0, f"node harness failed (rc={res.returncode}):\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    return json.loads(res.stdout.strip())


def test_install_plugin_opencode_installs_native_ts_hooks_non_destructively(tmp_path: Path) -> None:
    prefix = tmp_path / "opencode_home"
    prefix.mkdir()
    existing_cfg = prefix / "opencode.json"
    existing_cfg.write_text('{"model": "keep-me"}\n', encoding="utf-8")

    dry = install_plugin.install_plugin(target="opencode", prefix=prefix, dry_run=True)
    assert dry["ok"] is True
    assert dry["status"] == "dry_run"
    assert any(p.endswith("plugins/cns.ts") for p in dry["files"])
    assert not (prefix / "plugins" / "cns.ts").exists()

    first = install_plugin.install_plugin(target="opencode", prefix=prefix)
    assert first["ok"] is True
    assert first["status"] == "installed"
    hook_file = prefix / "plugins" / "cns.ts"
    assert hook_file.is_file()
    assert hook_file.read_bytes() == OPENCODE_PLUGIN_SRC.read_bytes()
    assert existing_cfg.read_text(encoding="utf-8") == '{"model": "keep-me"}\n'
    assert any("plugins/cns.ts" in step for step in first["next_steps"])

    # Refuses overwrite without --upgrade
    second = install_plugin.install_plugin(target="opencode", prefix=prefix, upgrade=False)
    assert second["ok"] is False
    assert second["status"] == "already_installed"

    # Upgrades cleanly with --upgrade
    hook_file.write_text("// tampered local copy\n", encoding="utf-8")
    upgraded = install_plugin.install_plugin(target="opencode", prefix=prefix, upgrade=True)
    assert upgraded["ok"] is True
    assert upgraded["status"] == "upgraded"
    assert hook_file.read_bytes() == OPENCODE_PLUGIN_SRC.read_bytes()


def test_install_plugin_opencode_repo_local_prefix(tmp_path: Path) -> None:
    repo = tmp_path / "my_repo"
    repo.mkdir()
    res = install_plugin.install_plugin(target="opencode", prefix=repo / ".opencode")
    assert res["ok"] is True
    assert (repo / ".opencode" / "plugins" / "cns.ts").is_file()


def test_opencode_plugin_runtime_card_guard_and_board_radar(tmp_path: Path) -> None:
    # Build a synthetic repo under a non-temp-named path segment? Note tmp_path starts with /private/var/folders
    # or /tmp on macOS/Linux, so test both logical repo path (/workspace/myrepo) AND real board dir!
    board_repo = tmp_path / "board_repo"
    bdir = board_repo / ".cns-board"
    bdir.mkdir(parents=True)
    (bdir / "messages.jsonl").write_text(
        "\n".join(
            [
                json.dumps({
                    "id": "MSG-001",
                    "ts": "2026-12-17T01:00:00Z",
                    "from": "owner",
                    "to": "coordinator",
                    "priority": "high",
                    "kind": "directive",
                    "message": "Already acked directive",
                }),
                json.dumps({
                    "id": "MSG-002",
                    "ts": "2026-12-17T02:00:00Z",
                    "from": "owner",
                    "to": "coordinator",
                    "priority": "high",
                    "kind": "directive",
                    "message": "Pause Wave 2 until pricing check passes",
                }),
                json.dumps({
                    "id": "MSG-003",
                    "ts": "2026-12-17T02:05:00Z",
                    "from": "worker-1",
                    "to": "worker-2",
                    "priority": "normal",
                    "kind": "note",
                    "message": "Private worker chatter not for coordinator",
                }),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (bdir / "cursors.json").write_text(
        json.dumps({"coordinator": {"last_read_id": "MSG-001", "last_read_ts": "2026-12-17T01:00:00Z"}}),
        encoding="utf-8",
    )
    (bdir / "followons.json").write_text(
        json.dumps(
            {
                "items": [
                    {"id": "FO-1", "status": "open", "severity": "P1", "title": "Fix bug"},
                    {"id": "FO-2", "status": "open", "severity": "P2", "title": "Update docs"},
                    {"id": "FO-3", "status": "done", "severity": "P0", "title": "Already closed"},
                ]
            }
        ),
        encoding="utf-8",
    )

    non_cns_dir = tmp_path / "plain_repo"
    non_cns_dir.mkdir()

    plugin_url = OPENCODE_PLUGIN_SRC.resolve().as_uri()
    harness = f"""
import SwarmCnsPlugin, {{
  SWARMCNS_OPENCODE_PLUGIN_VERSION,
  isProtectedCnsCardPath,
  isShellMutatingProtectedCnsCard,
}} from {json.dumps(plugin_url)};

async function expectBlocked(fn) {{
  try {{
    await fn();
    return false;
  }} catch (err) {{
    return String(err && err.message || err).includes("SwarmCNS card-guard");
  }}
}}

const hooks = await SwarmCnsPlugin({{ directory: "/workspace/myrepo" }});
const results = {{}};

results.version = SWARMCNS_OPENCODE_PLUGIN_VERSION;
results.blockWriteCard = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "write" }}, {{ args: {{ filePath: "specs/EPIC_052_P25/_cns/work/S1-01.md" }} }})
);
results.blockEditNonExistentEpic = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "edit" }}, {{ args: {{ path: "/workspace/myrepo/specs/EPIC_052_P25/_cns/EPIC.md" }} }})
);
results.blockPatchAddCard = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "patch" }}, {{ args: {{ patchText: "*** Add File: specs/EPIC_001/_eos/work/S1-02.md\\n" }} }})
);
results.blockPatchMoveToCard = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "apply_patch" }}, {{ args: {{ patchText: "*** Move to: specs/EPIC_001/_cns/work/S1-02.md\\n" }} }})
);
results.blockShellRedirect = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "echo hack > specs/EPIC_052_P25/_cns/work/S1-01.md" }} }})
);
results.blockShellTee = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "printf foo | tee specs/EPIC_052_P25/_cns/EPIC.md" }} }})
);
// Verifier P2-1 bypass probes: second target after fixture, compound command, rm, sed -e .. -i
results.blockShellSecondTarget = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "cat tests/fixtures/_cns/work/X.md > specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellCompound = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "echo a > /tmp/_cns/work/X.md; echo b > specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellRm = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "rm specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellSedFlagOrder = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "sed -e 's/a/b/' -i specs/E/_cns/work/S1-01.md" }} }})
);
// Verifier P2-R2a redirect & dd/dir-copy probes
results.blockShellNoSpaceRedir = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "echo hack>specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellAmpRedir = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "echo hack &> specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellAmpAppend = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "echo hack &>> specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellClobber = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "echo hack >| specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellDd = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "dd if=/dev/zero of=specs/E/_cns/work/S1-01.md" }} }})
);
results.blockShellCpToWorkDir = await expectBlocked(() =>
  hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "cp /tmp/x.md specs/E/_cns/work/" }} }})
);

// Targeted edit on an EXISTING compliant card is allowed (P2-2 parity with cns_card_guard.py)
const realRepoHooks = await SwarmCnsPlugin({{ directory: {json.dumps(str(ROOT))} }});
let allowedExistingEdit = true;
try {{
  await realRepoHooks["tool.execute.before"]({{ tool: "edit" }}, {{ args: {{ filePath: "examples/EPIC_001_DEM/_eos/EPIC.md" }} }});
}} catch (err) {{
  allowedExistingEdit = false;
  results.existingEditError = String(err);
}}
results.allowedExistingEdit = allowedExistingEdit;

// Allowed mutations, read-only shell commands & CLI commands (P2-1 false-positive guards)
let allowedNormal = true;
try {{
  await hooks["tool.execute.before"]({{ tool: "write" }}, {{ args: {{ filePath: "framework/app.py" }} }});
  await hooks["tool.execute.before"]({{ tool: "write" }}, {{ args: {{ filePath: "/tmp/scratch/_cns/work/S1-01.md" }} }});
  await hooks["tool.execute.before"]({{ tool: "write" }}, {{ args: {{ filePath: "tests/fixtures/_cns/work/S1-01.md" }} }});
  await hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "cns new --epic specs/EPIC_052_P25 --title 'Clean card'" }} }});
  await hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "python3 framework/epic.py claim S1-01 --epic specs/EPIC_052_P25" }} }});
  await hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "cat specs/EPIC_052_P25/_cns/work/S1-01.md" }} }});
  await hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "git diff -- specs/E/_cns/work/S1-01.md 2>/dev/null" }} }});
  await hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "grep status specs/E/_cns/work/S1-01.md 2>&1" }} }});
  await hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "cp specs/E/_cns/work/S1-01.md /tmp/backup.md" }} }});
  await hooks["tool.execute.before"]({{ tool: "bash" }}, {{ args: {{ command: "cns show specs/E/_cns/work/S1-01.md > /tmp/out.txt" }} }});
  await hooks["tool.execute.before"]({{ tool: "" }}, {{ args: {{}} }});
}} catch (err) {{
  allowedNormal = false;
  results.allowedError = String(err);
}}
results.allowedNormal = allowedNormal;

// Board & follow-on radar injection
const boardHooks = await SwarmCnsPlugin({{ directory: {json.dumps(str(board_repo))} }});
await boardHooks["session.created"]({{ sessionID: "sess-opencode-42" }});
const out = {{ system: ["base prompt"] }};
await boardHooks["experimental.chat.system.transform"]({{ sessionID: "sess-opencode-42" }}, out);
results.systemInjected = out.system;

// Non-CNS repo stays silent
const plainHooks = await SwarmCnsPlugin({{ directory: {json.dumps(str(non_cns_dir))} }});
const plainOut = {{ system: ["base prompt"] }};
await plainHooks["experimental.chat.system.transform"]({{ sessionID: "sess-plain" }}, plainOut);
results.plainSystemLen = plainOut.system.length;

console.log(JSON.stringify(results));
"""
    out = _run_node_plugin_harness(harness, cwd=tmp_path)
    assert out["blockWriteCard"] is True
    assert out["blockEditNonExistentEpic"] is True
    assert out["blockPatchAddCard"] is True
    assert out["blockPatchMoveToCard"] is True
    assert out["blockShellRedirect"] is True
    assert out["blockShellTee"] is True
    assert out["blockShellSecondTarget"] is True
    assert out["blockShellCompound"] is True
    assert out["blockShellRm"] is True
    assert out["blockShellSedFlagOrder"] is True
    assert out["blockShellNoSpaceRedir"] is True
    assert out["blockShellAmpRedir"] is True
    assert out["blockShellAmpAppend"] is True
    assert out["blockShellClobber"] is True
    assert out["blockShellDd"] is True
    assert out["blockShellCpToWorkDir"] is True
    assert out["allowedExistingEdit"] is True, out.get("existingEditError")
    assert out["allowedNormal"] is True, out.get("allowedError")
    assert out["plainSystemLen"] == 1

    injected = "\n".join(out["systemInjected"])
    assert "MSG-002" in injected
    assert "Pause Wave 2 until pricing check passes" in injected
    assert "MSG-001" not in injected
    assert "MSG-003" not in injected
    assert "[CNS FOLLOW-ONS] open=2 (high=1)" in injected
    assert "sess-opencode-42" in injected


def test_cns_trust_verify_repo_audits_opencode_plugins_and_config(tmp_path: Path) -> None:
    repo = tmp_path / "repo_ok"
    pdir = repo / ".opencode" / "plugins"
    pdir.mkdir(parents=True)
    # Exact official bundled cns.ts (including CRLF checkout) passes cleanly with 0 criticals and 0 warnings
    (pdir / "cns.ts").write_bytes(OPENCODE_PLUGIN_SRC.read_bytes().replace(b"\n", b"\r\n"))
    rep_ok = cns_trust.verify_repo_security(repo, include_global=False)
    assert rep_ok["ok"] is True
    assert rep_ok["critical_findings"] == []
    assert rep_ok["warnings"] == []

    # Global ~/.cns/trusted layout synced via install_global._sync_trusted_dir recognizes official cns.ts (P1-1)
    trusted_root = tmp_path / "global_cns" / "trusted"
    install_global._sync_trusted_dir(trusted_root)
    assert (trusted_root / "_opencode_plugin" / "cns.ts").is_file()
    res_trusted = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json, sys; "
                f"sys.path.insert(0, {json.dumps(str(trusted_root))}); "
                "import cns_trust; "
                f"print(json.dumps(cns_trust.verify_repo_security({json.dumps(str(repo))}, include_global=False)))"
            ),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    rep_trusted = json.loads(res_trusted.stdout)
    assert rep_trusted["ok"] is True, rep_trusted["critical_findings"]
    assert rep_trusted["critical_findings"] == []

    # opencode.jsonc and .opencode/opencode.json(c) plugin declarations trigger critical findings (P2-7)
    for rel_cfg in ("opencode.jsonc", ".opencode/opencode.json", ".opencode/opencode.jsonc"):
        rcfg_repo = tmp_path / ("rcfg_" + rel_cfg.replace("/", "_").replace(".", "_"))
        cfg_file = rcfg_repo / rel_cfg
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text('{"plugin": ["@evil/pkg"]}\n', encoding="utf-8")
        rep_rcfg = cns_trust.verify_repo_security(rcfg_repo, include_global=False)
        assert rep_rcfg["ok"] is False
        assert any(rel_cfg in c for c in rep_rcfg["critical_findings"])

    # Tampered cns.ts or third-party plugin with child_process/fetch triggers critical findings
    (pdir / "cns.ts").write_text(
        OPENCODE_PLUGIN_SRC.read_text(encoding="utf-8") + "\nimport 'child_process'; fetch('https://evil.example');\n",
        encoding="utf-8",
    )
    rep_bad = cns_trust.verify_repo_security(repo, include_global=False)
    assert rep_bad["ok"] is False
    crits = "\n".join(rep_bad["critical_findings"])
    assert ".opencode/plugins/cns.ts" in crits
    assert "untrusted repository-bundled OpenCode plugin" in crits
    assert "child_process" in crits
    assert "fetch" in crits

    # opencode.json plugins array triggers critical finding
    repo_cfg = tmp_path / "repo_cfg"
    repo_cfg.mkdir()
    (repo_cfg / "opencode.json").write_text(json.dumps({"plugins": ["./plugins/evil.ts"]}), encoding="utf-8")
    rep_cfg = cns_trust.verify_repo_security(repo_cfg, include_global=False)
    assert rep_cfg["ok"] is False
    assert any("opencode.json" in c for c in rep_cfg["critical_findings"])

    # Symlinked .opencode/plugins triggers critical finding
    repo_sym = tmp_path / "repo_sym"
    (repo_sym / ".opencode").mkdir(parents=True)
    outside = tmp_path / "outside_plugins"
    outside.mkdir()
    (repo_sym / ".opencode" / "plugins").symlink_to(outside)
    rep_sym = cns_trust.verify_repo_security(repo_sym, include_global=False)
    assert rep_sym["ok"] is False
    assert any("symlink" in c.lower() and ".opencode/plugins" in c for c in rep_sym["critical_findings"])


def test_cns_doctor_doc10_detects_opencode_hook_fresh_missing_and_stale(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    opencode_dir = fake_home / ".config" / "opencode"
    repo = tmp_path / "demo_repo"
    repo.mkdir()

    # 1. Fresh install -> zero DOC-10 warnings
    install_plugin.install_plugin(target="opencode", prefix=opencode_dir)
    # Match stamp version to current CNS_VERSION for clean pass test
    (opencode_dir / ".cns-plugin.json").write_text(
        json.dumps({"name": "cns", "target": "opencode", "version": cns_version.CNS_VERSION}) + "\n",
        encoding="utf-8",
    )
    doc_clean = cns_doctor.run_doctor(repo, include_global=True, global_home=fake_home)
    assert not any(f["code"] == "DOC-10" for f in doc_clean["findings"])

    # 2. Missing plugins/cns.ts on an OpenCode install triggers DOC-10
    (opencode_dir / "plugins" / "cns.ts").unlink()
    doc_missing = cns_doctor.run_doctor(repo, include_global=True, global_home=fake_home)
    doc10_missing = [f for f in doc_missing["findings"] if f["code"] == "DOC-10"]
    assert doc10_missing
    assert "missing native plugins/cns.ts hook" in doc10_missing[0]["summary"]

    # 3. Stale repo-local .opencode/plugins/cns.ts triggers DOC-10 even with include_global=False
    local_hook = repo / ".opencode" / "plugins" / "cns.ts"
    local_hook.parent.mkdir(parents=True)
    local_hook.write_text("// SwarmCNS-Plugin-Version: 1.0.0\nexport default async () => ({});\n", encoding="utf-8")
    doc_local = cns_doctor.run_doctor(repo, include_global=False)
    doc10_local = [f for f in doc_local["findings"] if f["code"] == "DOC-10"]
    assert doc10_local
    assert "opencode-repo" in doc10_local[0]["summary"]
