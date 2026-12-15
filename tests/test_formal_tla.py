"""Structural and runner verification tests for SwarmCNS TLA+ models (`formal/tla/` + `scripts/run_tlc.py`)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TLA_DIR = ROOT / "formal" / "tla"
RUN_TLC = ROOT / "scripts" / "run_tlc.py"

sys.path.insert(0, str(ROOT / "scripts"))
import check_cns_invariants  # noqa: E402
import run_tlc  # noqa: E402


EXPECTED_MODELS: dict[str, dict[str, object]] = {
    "CnsClaimReorder": {
        "models": ["framework/epic.py", "framework/cns_control.py", "framework/cns_board.py"],
        "flag": "AllowBuggyRace",
        "invariants": [
            "NoDoubleClaim",
            "NoOverlappingActivePaths",
            "ClaimedCardImmutable",
            "PrecedenceRespected",
            "NoNestedLockDeadlock",
            "ClaimEpochFencing",
        ],
    },
    "CnsControlSync": {
        "models": ["framework/cns_board.py"],
        "flag": "AllowBuggyMerge",
        "invariants": [
            "PauseBeatsConcurrentResume",
            "PausedBlocksNewClaims",
            "SingleWinnerReservation",
            "NoCrossUserMessageTamper",
        ],
    },
    "CnsCommunityApplicationFlow": {
        "models": ["framework/cns_community.py"],
        "flag": "BuggyMode",
        "invariants": [
            "RevokedNeverReplaysInvite",
            "NonLeaderNeverAcceptsOrKicks",
            "NoDuplicateActiveMembership",
            "MonotonicRevocations",
        ],
    },
    "CnsPortfolioCsrfIsolation": {
        "models": ["framework/cns_site.py"],
        "flag": "BuggyMode",
        "invariants": [
            "NoCrossRepoCsrfMutation",
            "ReadOnlyOrUntrustedNeverMutated",
            "NoStalePostMutationCacheRead",
        ],
    },
    "CnsWorktreeRewind": {
        "models": ["framework/cns_worktree.py", "framework/cns_rewind.py"],
        "flag": "AllowBuggyRace",
        "invariants": [
            "ArchiveBeforeReset",
            "NoStaleEpochWorktreeMutation",
            "PrimaryEosAuthority",
            "NoNestedLockDeadlock",
        ],
    },
    "CnsAutopilotKillSwitch": {
        "models": [
            "framework/cns_autopilot_kernel.py",
            "framework/cns_reflex.py",
            "framework/cns_board.py",
            "modules/autopilot/watchdog.py",
            "modules/autopilot/autopilot.py",
        ],
        "flag": "AllowBuggyRace",
        "invariants": [
            "InvNoPostHaltDispatch",
            "InvNoOrphanPgidAfterKill",
            "InvDirtyWorkArchivedBeforeReset",
            "InvReflexHopBounded",
            "InvNoNestedLocks",
        ],
    },
    "CnsChainFollowOnLifecycle": {
        "models": ["framework/cns_chain.py", "framework/cns_followon.py"],
        "flag": "BuggyFlag",
        "invariants": [
            "NoLaunchAfterKillSwitch",
            "NoLaunchOnBlockedUpstream",
            "NoLaunchOnDriftedManifest",
            "ConcurrencyCapRespected",
            "DecisionUnblocksOnlyAfterHumanAnswer",
            "NoAgentDecisionSpoof",
            "SingleFollowOnResolution",
            "NoDoublePromote",
        ],
    },
}


def _extract_cfg_constants(cfg_text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in cfg_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("\\*"):
            continue
        m = re.match(r"^([A-Za-z0-9_]+)\s*=\s*(.+)$", stripped)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def _extract_cfg_invariants(cfg_text: str) -> list[str]:
    invs: list[str] = []
    for line in cfg_text.splitlines():
        stripped = line.strip()
        m = re.match(r"^INVARIANT\s+([A-Za-z0-9_]+)\b", stripped)
        if m:
            invs.append(m.group(1))
    return invs


def test_tla_specs_and_configs_exist_with_valid_headers() -> None:
    for mod_name, meta in EXPECTED_MODELS.items():
        tla_path = TLA_DIR / f"{mod_name}.tla"
        fixed_cfg = TLA_DIR / f"{mod_name}_Fixed.cfg"
        buggy_cfg = TLA_DIR / f"{mod_name}_Buggy.cfg"
        assert tla_path.is_file(), f"Missing {tla_path}"
        assert fixed_cfg.is_file(), f"Missing {fixed_cfg}"
        assert buggy_cfg.is_file(), f"Missing {buggy_cfg}"

        tla_text = tla_path.read_text(encoding="utf-8")
        assert f"---- MODULE {mod_name} ----" in tla_text
        assert "\n====" in tla_text
        assert "EXTENDS Naturals, Sequences, FiniteSets, TLC" in tla_text
        assert re.search(r"(?m)^Init\s*==", tla_text)
        assert re.search(r"(?m)^Next\s*==", tla_text)
        assert re.search(r"(?m)^Spec\s*==", tla_text)

        # Verify Models: header names exact existing repo files
        models_line = re.search(r"Models:\s*(.+)", tla_text)
        assert models_line is not None, f"Missing Models: header in {tla_path}"
        declared_paths = [
            tok.strip().rstrip(".,;:")
            for tok in models_line.group(1).split(",")
            if tok.strip()
        ]
        for expected_path in meta["models"]:  # type: ignore[attr-defined]
            assert expected_path in declared_paths, f"{expected_path} missing from Models: in {tla_path}"
        for rel_path in declared_paths:
            assert (ROOT / rel_path).is_file(), f"Models: references non-existent file {rel_path}"

        # Verify all required invariants are defined in .tla and listed in both .cfg files
        fixed_text = fixed_cfg.read_text(encoding="utf-8")
        buggy_text = buggy_cfg.read_text(encoding="utf-8")
        assert "SPECIFICATION Spec" in fixed_text
        assert "SPECIFICATION Spec" in buggy_text

        fixed_invs = _extract_cfg_invariants(fixed_text)
        buggy_invs = _extract_cfg_invariants(buggy_text)
        for inv in meta["invariants"]:  # type: ignore[attr-defined]
            assert re.search(rf"(?m)^{re.escape(inv)}\s*==", tla_text), f"Invariant {inv} not defined in {tla_path}"
            assert inv in fixed_invs, f"Invariant {inv} missing in {fixed_cfg}"
            assert inv in buggy_invs, f"Invariant {inv} missing in {buggy_cfg}"

        # Verify Fixed sets bug flag FALSE and Buggy sets it TRUE
        flag = str(meta["flag"])
        fixed_consts = _extract_cfg_constants(fixed_text)
        buggy_consts = _extract_cfg_constants(buggy_text)
        assert fixed_consts.get(flag) == "FALSE", f"{fixed_cfg} must set {flag} = FALSE"
        assert buggy_consts.get(flag) == "TRUE", f"{buggy_cfg} must set {flag} = TRUE"


def test_run_tlc_discover_and_list() -> None:
    configs = run_tlc.discover_configs(TLA_DIR)
    by_name = {c["config"].name: c["expected"] for c in configs}
    assert by_name == {
        "CnsClaimReorder_Buggy.cfg": "fail",
        "CnsClaimReorder_Fixed.cfg": "pass",
        "CnsControlSync_Buggy.cfg": "fail",
        "CnsControlSync_Fixed.cfg": "pass",
        "CnsCommunityApplicationFlow_Buggy.cfg": "fail",
        "CnsCommunityApplicationFlow_Fixed.cfg": "pass",
        "CnsPortfolioCsrfIsolation_Buggy.cfg": "fail",
        "CnsPortfolioCsrfIsolation_Fixed.cfg": "pass",
        "CnsWorktreeRewind_Buggy.cfg": "fail",
        "CnsWorktreeRewind_Fixed.cfg": "pass",
        "CnsAutopilotKillSwitch_Buggy.cfg": "fail",
        "CnsAutopilotKillSwitch_Fixed.cfg": "pass",
        "CnsStaleLockRace_Buggy.cfg": "fail",
        "CnsStaleLockRace_Fixed.cfg": "pass",
        "CnsAutopilotSelfHealLoop_Buggy.cfg": "fail",
        "CnsAutopilotSelfHealLoop_Fixed.cfg": "pass",
        "CnsPolicyEpochDecisionBlock_Buggy.cfg": "fail",
        "CnsPolicyEpochDecisionBlock_Fixed.cfg": "pass",
        "CnsRemoteCasLease_Buggy.cfg": "fail",
        "CnsRemoteCasLease_Fixed.cfg": "pass",
        "CnsSwarmAutopilotBridge_Buggy.cfg": "fail",
        "CnsSwarmAutopilotBridge_Fixed.cfg": "pass",
        "CnsAmbientConflictArbiter_Buggy.cfg": "fail",
        "CnsAmbientConflictArbiter_Fixed.cfg": "pass",
        "CnsChainFollowOnLifecycle_Buggy.cfg": "fail",
        "CnsChainFollowOnLifecycle_Fixed.cfg": "pass",
    }

    proc = subprocess.run(
        [sys.executable, str(RUN_TLC), "--list", "--json"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert len(payload["configs"]) == 26


def test_run_tlc_missing_jar_graceful_and_required_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing_jar = tmp_path / "nonexistent_tla2tools.jar"
    monkeypatch.setenv("TLA2TOOLS_JAR", str(missing_jar))
    monkeypatch.setattr(run_tlc, "find_tla2tools_jar", lambda explicit_jar=None, repo_root=ROOT: None)

    # Without --require-tlc: graceful skip (exit 0)
    assert run_tlc.main(["--jar", str(missing_jar), "--json"]) == 0
    # With --require-tlc: strict failure (exit 2)
    assert run_tlc.main(["--jar", str(missing_jar), "--require-tlc", "--json"]) == 2


def test_run_tlc_cli_missing_jar_subprocess(tmp_path: Path) -> None:
    env = dict(os.environ)
    env["TLA2TOOLS_JAR"] = str(tmp_path / "absent.jar")
    proc_req = subprocess.run(
        [sys.executable, str(RUN_TLC), "--jar", str(tmp_path / "absent.jar"), "--require-tlc", "--json"],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_req.returncode == 2
    payload = json.loads(proc_req.stdout)
    assert payload["ok"] is False
    assert "tla2tools.jar" in payload["error"] or "java" in payload["error"]


def test_run_single_config_pass_and_buggy_fail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_jar = tmp_path / "tla2tools.jar"
    fake_jar.write_bytes(b"")
    fixed_entry = {
        "config": TLA_DIR / "CnsClaimReorder_Fixed.cfg",
        "config_rel": "formal/tla/CnsClaimReorder_Fixed.cfg",
        "tla": TLA_DIR / "CnsClaimReorder.tla",
        "tla_rel": "formal/tla/CnsClaimReorder.tla",
        "module": "CnsClaimReorder",
        "expected": "pass",
    }
    buggy_entry = {
        "config": TLA_DIR / "CnsClaimReorder_Buggy.cfg",
        "config_rel": "formal/tla/CnsClaimReorder_Buggy.cfg",
        "tla": TLA_DIR / "CnsClaimReorder.tla",
        "tla_rel": "formal/tla/CnsClaimReorder.tla",
        "module": "CnsClaimReorder",
        "expected": "fail",
    }

    def _mock_run_pass(cmd, **_kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout="Model checking completed. No error has been found.\n1234 states generated, 512 distinct states found, 0 states left on queue.",
            stderr="",
        )

    def _mock_run_violation(cmd, **_kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(
            cmd,
            12,
            stdout="Error: Invariant ClaimEpochFencing is violated.\n42 states generated, 18 distinct states found",
            stderr="",
        )

    monkeypatch.setattr(run_tlc.subprocess, "run", _mock_run_pass)
    res_fixed_ok = run_tlc.run_single_config(fixed_entry, java_bin="java", jar_path=fake_jar)
    assert res_fixed_ok["ok"] is True
    assert res_fixed_ok["distinct_states"] == 512

    res_buggy_unexpected_pass = run_tlc.run_single_config(buggy_entry, java_bin="java", jar_path=fake_jar)
    assert res_buggy_unexpected_pass["ok"] is False

    monkeypatch.setattr(run_tlc.subprocess, "run", _mock_run_violation)
    res_buggy_caught = run_tlc.run_single_config(buggy_entry, java_bin="java", jar_path=fake_jar)
    assert res_buggy_caught["ok"] is True
    assert res_buggy_caught["violated_invariant"] == "ClaimEpochFencing"

    res_fixed_failed = run_tlc.run_single_config(fixed_entry, java_bin="java", jar_path=fake_jar)
    assert res_fixed_failed["ok"] is False


# ---------------------------------------------------------------------------
# AST & Hygiene Ratchet Tests (scripts/check_cns_invariants.py)
# ---------------------------------------------------------------------------


def _write_tree(base: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return base


def test_ratchet_import_boundaries_allowlist_and_relative_escapes(tmp_path: Path) -> None:
    # Valid-pass: export_cns_tables_to_lean.py imports lean_audit; framework uses intra-package relative import
    valid_root = _write_tree(
        tmp_path / "valid_repo",
        {
            "framework/_atomic.py": "def w(): pass\n",
            "framework/good.py": "from . import _atomic\nimport yaml\n",
            "modules/lean/lean_audit.py": "def audit(): pass\n",
            "modules/lean/sub.py": "from . import lean_audit\n",
            "modules/ops/ops.py": "import json\n",
            "scripts/export_cns_tables_to_lean.py": "import lean_audit\nfrom modules.lean import lean_audit as la\n",
        },
    )
    errs_ok: list[str] = []
    check_cns_invariants.check_zero_dep_imports(errs_ok, repo_root=valid_root)
    assert errs_ok == [], errs_ok

    # Negative: disallowed module import in export_cns_tables_to_lean, other script importing lean_audit,
    # framework -> modules, cross-module modules/A -> modules/B, and escaping relative imports
    bad_root = _write_tree(
        tmp_path / "bad_repo",
        {
            "framework/_atomic.py": "def w(): pass\n",
            "framework/bad_mod.py": "import lean_audit\nfrom ..modules.ops import ops\n",
            "modules/lean/lean_audit.py": "def audit(): pass\n",
            "modules/ops/bad_cross.py": "from modules.lean import lean_audit\nfrom ...framework import _atomic\n",
            "scripts/export_cns_tables_to_lean.py": "import ops\n",
            "scripts/other_script.py": "import lean_audit\n",
        },
    )
    errs_bad: list[str] = []
    check_cns_invariants.check_zero_dep_imports(errs_bad, repo_root=bad_root)
    joined = "\n".join(errs_bad)
    assert "Forbidden framework/ -> modules/ import 'lean_audit'" in joined
    assert "Forbidden escaping relative import" in joined
    assert "Forbidden cross-module from-import 'modules.lean'" in joined
    assert "Disallowed import 'ops' in scripts/export_cns_tables_to_lean.py" in joined
    assert "Disallowed import 'lean_audit' in scripts/other_script.py" in joined


def test_ratchet_dangerous_apis_and_spec_from_file_location(tmp_path: Path) -> None:
    ok_root = _write_tree(
        tmp_path / "ok_apis",
        {
            "framework/cns_config.py": (
                "import importlib.util\n"
                "def load_it(p):\n"
                "    return importlib.util.spec_from_file_location('m', p)\n"
            ),
            "modules/ops/clean.py": "import json\ndef f(): return json.dumps({'ok': True})\n",
        },
    )
    errs_ok: list[str] = []
    check_cns_invariants.check_dangerous_apis(errs_ok, repo_root=ok_root)
    assert errs_ok == [], errs_ok

    bad_root = _write_tree(
        tmp_path / "bad_apis",
        {
            "modules/ops/sneaky.py": (
                "import builtins\n"
                "import os\n"
                "from importlib.util import *\n"
                "def f(x):\n"
                "    ref = importlib.util.spec_from_file_location\n"
                "    fn = getattr(builtins, 'eval')\n"
                "    os.popen('id')\n"
                "    return builtins.exec(x)\n"
            ),
        },
    )
    errs_bad: list[str] = []
    check_cns_invariants.check_dangerous_apis(errs_bad, repo_root=bad_root)
    joined = "\n".join(errs_bad)
    assert "spec_from_file_location" in joined
    assert "Forbidden dynamic getattr('eval')" in joined
    assert "Forbidden os.popen()" in joined
    assert "Forbidden builtins.exec()" in joined


def test_ratchet_eos_site_post_gates_live_and_synthetic(tmp_path: Path) -> None:
    # Live repository framework/cns_site.py must pass cleanly
    live_errs: list[str] = []
    check_cns_invariants.check_eos_site_post_gates(live_errs, repo_root=ROOT)
    assert live_errs == [], live_errs

    # Synthetic valid-pass cns_site.py
    valid_site = tmp_path / "valid_eos_site.py"
    valid_site.write_text(
        """
class _RepoContext:
    def __init__(self, requested_writable, forced_readonly):
        self.forced_readonly = bool(forced_readonly)
        self.writable = bool(requested_writable and not forced_readonly)

class _Handler:
    def do_POST(self):
        self._handle_post()

    def _handle_post(self):
        if not self._check_host():
            return
        if parsed.path.startswith("/api/repos/"):
            ctx = repo_registry.get("r1")
            route_path = "/api/sentinels"
        else:
            ctx = primary_ctx
            route_path = parsed.path

        if route_path == "/api/rules-check":
            if not self._check_csrf(ctx):
                return
            self._send_json(200, {"ok": True})
            return

        if route_path == "/api/sentinels":
            if not ctx.writable:
                self._send_readonly_error(ctx, "manage sentinels")
                return
            if not self._check_csrf(ctx):
                return
            body = self._read_json_body()
            ctx.invalidate_cache()
            return
""",
        encoding="utf-8",
    )
    syn_ok: list[str] = []
    check_cns_invariants.check_eos_site_post_gates(syn_ok, site_path=valid_site, repo_root=tmp_path)
    assert syn_ok == [], syn_ok

    # Synthetic negative cases: missing forced_readonly gate, missing _check_host,
    # missing _check_csrf, missing ctx.writable, pre-gate _read_json_body, mutating readonly route,
    # and unrecognized startswith bypass
    bad_site = tmp_path / "bad_eos_site.py"
    bad_site.write_text(
        """
class _RepoContext:
    def __init__(self, requested_writable, forced_readonly):
        self.writable = bool(requested_writable)

class _Handler:
    def do_POST(self):
        self._handle_post()

    def _handle_post(self):
        if route_path == "/api/no-csrf":
            if not ctx.writable:
                return
            return
        if route_path == "/api/no-writable":
            if not self._check_csrf(ctx):
                return
            return
        if route_path == "/api/pre-gate-read":
            body = self._read_json_body()
            if not ctx.writable:
                return
            if not self._check_csrf(ctx):
                return
            return
        if route_path == "/api/rules-check":
            if not self._check_csrf(ctx):
                return
            self._read_json_body()
            return
        if route_path.startswith("/api/backdoor"):
            return
""",
        encoding="utf-8",
    )
    syn_bad: list[str] = []
    check_cns_invariants.check_eos_site_post_gates(syn_bad, site_path=bad_site, repo_root=tmp_path)
    joined = "\n".join(syn_bad)
    assert "must gate self.writable with forced_readonly" in joined
    assert "missing mandatory top-level `if not self._check_host(): return`" in joined

    # Also test route-level violations when _check_host IS present
    bad_routes = tmp_path / "bad_routes_site.py"
    bad_routes.write_text(
        bad_site.read_text(encoding="utf-8").replace(
            "def _handle_post(self):\n",
            "def _handle_post(self):\n        if not self._check_host():\n            return\n",
        ),
        encoding="utf-8",
    )
    route_errs: list[str] = []
    check_cns_invariants.check_eos_site_post_gates(route_errs, site_path=bad_routes, repo_root=tmp_path)
    r_joined = "\n".join(route_errs)
    assert "['/api/no-csrf'] missing mandatory `if not self._check_csrf(ctx): return`" in r_joined
    assert "['/api/no-writable'] missing mandatory `if not ctx.writable: ... return`" in r_joined
    assert "['/api/pre-gate-read'] calls _read_json_body() BEFORE _check_csrf/writable gate" in r_joined
    assert "Read-only POST route ['/api/rules-check'] calls mutating helper _read_json_body()" in r_joined
    assert "Unrecognized POST route dispatch condition" in r_joined

    # Negative: unguarded `elif` POST route branch, `else:` mutation fallback, and unguarded do_PATCH
    elif_site = tmp_path / "elif_routes_site.py"
    elif_site.write_text(
        """
class _RepoContext:
    def __init__(self, requested_writable, forced_readonly):
        self.forced_readonly = bool(forced_readonly)
        self.writable = bool(requested_writable and not forced_readonly)

class _Handler:
    def do_POST(self):
        self._handle_post()

    def do_PATCH(self):
        self._send_json(405, {"error": "method_not_allowed"})

    def _handle_post(self):
        if not self._check_host():
            return
        if route_path == "/api/ok":
            if not ctx.writable:
                return
            if not self._check_csrf(ctx):
                return
            return
        elif route_path == "/api/sneaky-elif":
            self._read_json_body()
            return
        else:
            self._read_json_body()
""",
        encoding="utf-8",
    )
    elif_errs: list[str] = []
    check_cns_invariants.check_eos_site_post_gates(elif_errs, site_path=elif_site, repo_root=tmp_path)
    e_joined = "\n".join(elif_errs)
    assert "do_PATCH must guard with self._check_host()" in e_joined
    assert "['/api/sneaky-elif'] missing mandatory `if not self._check_csrf(ctx): return`" in e_joined
    assert "['/api/sneaky-elif'] missing mandatory `if not ctx.writable: ... return`" in e_joined
    assert "POST fallback else-branch calls _read_json_body() outside route gate" in e_joined


def test_ratchet_embed_site_assets_zero_html_sinks_and_zero_cdn(tmp_path: Path) -> None:
    # Live repo assets must pass cleanly
    live_errs: list[str] = []
    check_cns_invariants.check_site_assets(live_errs, repo_root=ROOT)
    assert live_errs == [], live_errs

    # Valid-pass synthetic embed assets (including allowed W3C SVG XML namespace)
    ok_assets = _write_tree(
        tmp_path / "ok_assets",
        {
            "cns-widget.js": 'var SVG_NS = "http://www.w3.org/2000/svg";\nnode.textContent = "safe";\n',
            "embed.html": '<!doctype html><script src="./cns-widget.js"></script><main id="m"></main>\n',
        },
    )
    ok_errs: list[str] = []
    check_cns_invariants.check_site_assets(ok_errs, assets_dir=ok_assets, repo_root=tmp_path)
    assert ok_errs == [], ok_errs

    # Negative: DOM HTML sinks and external CDN references in cns-widget.js & embed.html
    bad_assets = _write_tree(
        tmp_path / "bad_assets",
        {
            "cns-widget.js": (
                'el.innerHTML = "<b>x</b>";\n'
                'var u = "https://cdn.jsdelivr.net/npm/foo.js";\n'
            ),
            "embed.html": (
                '<script src="https://unpkg.com/bad.js"></script>\n'
                '<script>document.write("x");</script>\n'
            ),
        },
    )
    bad_errs: list[str] = []
    check_cns_invariants.check_site_assets(bad_errs, assets_dir=bad_assets, repo_root=tmp_path)
    joined = "\n".join(bad_errs)
    assert "Forbidden DOM HTML sink 'innerHTML'" in joined
    assert "Forbidden external CDN/URL reference 'https://cdn.jsdelivr.net/npm/foo.js'" in joined
    assert "External CDN <script>/<link> tag found" in joined
    assert "Forbidden DOM HTML sink 'document.write'" in joined


def test_ratchet_ops_pii_tracked_gate(tmp_path: Path) -> None:
    # Live repo tracked files must pass cleanly
    live_errs: list[str] = []
    check_cns_invariants.check_ops_pii_tracked_gate(live_errs, repo_root=ROOT)
    assert live_errs == [], live_errs

    # Valid-pass synthetic tracked files: showcase examples, tests, docs, .env.example, and redacted CRM card
    ok_root = _write_tree(
        tmp_path / "ok_ops",
        {
            "examples/showcase/CRM-01.md": "contact: Hannah <hannah@northwind.example>\n",
            "tests/test_ops.py": "email = 'real@person.com'\n",
            "specs/EPIC_001/CRM-02.md": "pii_redacted: true\ncontact: '[REDACTED_EMAIL] <lead@partner.example>'\n",
            ".env.example": "CNS_PORT=8765\n",
        },
    )
    ok_errs: list[str] = []
    check_cns_invariants.check_ops_pii_tracked_gate(
        ok_errs,
        repo_root=ok_root,
        tracked_files=[
            "examples/showcase/CRM-01.md",
            "tests/test_ops.py",
            "specs/EPIC_001/CRM-02.md",
            ".env.example",
        ],
    )
    assert ok_errs == [], ok_errs

    # Negative: tracked private paths, key/env files, ops export dumps, and raw PII/secrets in tracked CRM card
    bad_root = _write_tree(
        tmp_path / "bad_ops",
        {
            ".eos-local/ops/crm.json": "{}",
            "internal/founder-private/CRM-01.md": "secret",
            "exports/ops-export-2026.csv": "name,email\n",
            "certs/server.key": "key",
            ".env.local": "SECRET=1\n",
            "specs/EPIC_001/CRM-09.md": (
                "contact: Jane Doe <jane@realcompany.com>\n"
                "phone: 415-555-0199\n"
                "ssn: 123-45-6789\n"
                "token: ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456\n"
            ),
        },
    )
    bad_errs: list[str] = []
    check_cns_invariants.check_ops_pii_tracked_gate(
        bad_errs,
        repo_root=bad_root,
        tracked_files=[
            ".eos-local/ops/crm.json",
            "internal/founder-private/CRM-01.md",
            "exports/ops-export-2026.csv",
            "certs/server.key",
            ".env.local",
            "specs/EPIC_001/CRM-09.md",
        ],
    )
    joined = "\n".join(bad_errs)
    assert "Forbidden Git-tracked private/ops path: .eos-local/ops/crm.json" in joined
    assert "Forbidden Git-tracked private/ops path: internal/founder-private/CRM-01.md" in joined
    assert "Forbidden Git-tracked ops/CRM PII export file: exports/ops-export-2026.csv" in joined
    assert "Forbidden Git-tracked private key file: certs/server.key" in joined
    assert "Forbidden Git-tracked .env file: .env.local" in joined
    assert "Unredacted email PII in tracked specs/EPIC_001/CRM-09.md:1" in joined
    assert "Unredacted US phone number in tracked specs/EPIC_001/CRM-09.md:2" in joined
    assert "Unredacted SSN in tracked specs/EPIC_001/CRM-09.md:3" in joined
    assert "Unredacted GitHub personal access token in tracked specs/EPIC_001/CRM-09.md:4" in joined


