"""Formal Lean 4 17-module parity, AST security ratchets, and seeded chaos/property fuzz suite for EOS v1.4.0 (EPIC_020_GRD S2-02)."""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import string
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, FRAMEWORK, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import check_eos_invariants  # noqa: E402
import eos_backlog  # noqa: E402
import eos_diff  # noqa: E402
import eos_privacy  # noqa: E402
import eos_sandbox  # noqa: E402
import eos_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import export_eos_tables_to_lean  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_git_repo(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test@example.com")
    return repo


# ---------------------------------------------------------------------------
# 1. Formal Lean 4 Export Parity (22 Modules, 0 sorry, 0 axiom)
# ---------------------------------------------------------------------------


def test_lean_4_17_modules_exported_zero_sorry_and_in_root_module() -> None:
    mismatches = export_eos_tables_to_lean.check_lean_files()
    assert mismatches == []

    root_lean = (ROOT / "formal" / "lean" / "EOSFormal.lean").read_text(encoding="utf-8")
    imports = re.findall(r"^import\s+(EOSFormal\.[A-Za-z0-9_]+)\s*$", root_lean, re.M)
    assert len(imports) == 58
    for expected_mod in (
        "EOSFormal.CardPrivacyGateMatrix",
        "EOSFormal.DirtyDiffGateMatrix",
        "EOSFormal.BacklogPromotionGateMatrix",
        "EOSFormal.CrossModelAuditGateMatrix",
        "EOSFormal.PrProofGateMatrix",
        "EOSFormal.InitSafetyGateMatrix",
        "EOSFormal.ReplayExportFilterMatrix",
        "EOSFormal.McpResourcePrivacyMatrix",
        "EOSFormal.WorktreeReleaseGateMatrix",
        "EOSFormal.RewindGateMatrix",
        "EOSFormal.TopControlGateMatrix",
        "EOSFormal.FinopsAttributionGateMatrix",
        "EOSFormal.RecallPrivacyBridgeMatrix",
        "EOSFormal.RecallEmbeddingSsrfMatrix",
        "EOSFormal.WakeOnTriggerGateMatrix",
        "EOSFormal.BakeoffDispatchGateMatrix",
        "EOSFormal.OtlpReceiverGateMatrix",
    ):
        assert expected_mod in imports

    lean_dir = ROOT / "formal" / "lean" / "EOSFormal"
    lean_files = sorted(lean_dir.glob("*.lean"))
    assert len(lean_files) == 58
    for lf in lean_files:
        txt = lf.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", txt), f"Found sorry in {lf.name}"
        assert not re.search(r"^axiom\b", txt, re.M), f"Found axiom in {lf.name}"


def test_card_privacy_gate_matrix_lean_parity_and_theorems() -> None:
    txt = (ROOT / "formal" / "lean" / "EOSFormal" / "CardPrivacyGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "staged_or_tracked_private_always_blocks",
        "private_policy_in_non_private_stream_never_allowed",
        "non_gitignored_private_stream_never_allowed",
        "allow_tracked_iff",
        "allow_private_gitignored_iff",
        "redirect_to_private_stream_iff",
        "block_private_in_tracked_path_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*CardPrivacyDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 32
    parsed = {
        (mp == "true", ps == "true", gi == "true", st == "true", ar == "true"): dec
        for mp, ps, gi, st, ar, dec in arms
    }
    for mp in (False, True):
        for ps in (False, True):
            for gi in (False, True):
                for st in (False, True):
                    for ar in (False, True):
                        expected = eos_privacy.evaluate_card_privacy_gate(mp, ps, gi, st, ar)
                        assert parsed[(mp, ps, gi, st, ar)] == expected


def test_dirty_diff_gate_matrix_lean_parity_and_theorems() -> None:
    txt = (ROOT / "formal" / "lean" / "EOSFormal" / "DirtyDiffGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "public_export_always_denies",
        "remote_worktree_never_allows_live_diff",
        "missing_worktree_never_allows_live_diff",
        "outside_boundary_never_allows_live_diff",
        "sensitive_file_never_allows_live_diff",
        "allow_live_diff_iff",
        "redact_sensitive_file_iff",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*DirtyDiffDecision\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 32
    parsed = {
        (pub == "true", rem == "true", wt == "true", bd == "true", sn == "true"): dec
        for pub, rem, wt, bd, sn, dec in arms
    }
    for pub in (False, True):
        for rem in (False, True):
            for wt in (False, True):
                for bd in (False, True):
                    for sn in (False, True):
                        expected = eos_diff.evaluate_dirty_diff_gate(pub, rem, wt, bd, sn)
                        assert parsed[(pub, rem, wt, bd, sn)] == expected


def test_backlog_promotion_gate_matrix_lean_parity_and_theorems() -> None:
    txt = (ROOT / "formal" / "lean" / "EOSFormal" / "BacklogPromotionGateMatrix.lean").read_text(encoding="utf-8")
    for thm in (
        "unclosed_promoted_source_always_errors",
        "mismatched_promotion_link_never_ok",
        "mismatched_promotion_link_errors_when_source_closed",
        "stale_watchlist_never_ok",
        "stale_watchlist_errors_when_links_valid",
        "open_source_shipped_epic_overlap_never_ok",
        "ok_iff_all_invariants_satisfied",
        "gate_exhaustive_coverage",
    ):
        assert re.search(rf"\btheorem\s+{re.escape(thm)}\b", txt), f"Missing theorem {thm}"

    arms = re.findall(
        r"^\s*\|\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false),\s*(true|false)\s*=>\s*BacklogPromotionVerdict\.(\w+)\s*$",
        txt,
        flags=re.MULTILINE,
    )
    assert len(arms) == 64
    parsed = {
        (a == "true", b == "true", c == "true", d == "true", e == "true", f == "true"): dec
        for a, b, c, d, e, f, dec in arms
    }
    for a in (False, True):
        for b in (False, True):
            for c in (False, True):
                for d in (False, True):
                    for e in (False, True):
                        for f in (False, True):
                            expected = eos_backlog.evaluate_backlog_promotion_gate(a, b, c, d, e, f)
                            assert parsed[(a, b, c, d, e, f)] == expected


# ---------------------------------------------------------------------------
# 2. Seeded Chaos Fuzzing — Privacy Gate, Policy Matching & Git Checks (550+ trials)
# ---------------------------------------------------------------------------


def test_fuzz_privacy_gate_and_policy_matching_600_trials() -> None:
    rng = random.Random(20261401)
    categories = ["crm", "ideas", "watchlist", "notes", "marketing", "advisory", "epics", "ops"]
    stream_names = ["crm-private", "crm-public", "ideas-backlog", "core-epics", "founder-notes", "advisory-board"]
    tag_pool = ["public", "infra", "secret", "confidential", "founder-only", "pii", "testing", "docs"]
    visibilities: list[str | None] = [None, "public", "tracked", "private"]

    for _ in range(600):
        force_cats = rng.sample(categories, k=rng.randint(0, 3))
        force_streams = rng.sample(["crm-*", "founder-*", "ideas-backlog", "advisory*"], k=rng.randint(0, 2))
        force_tags = rng.sample(["secret", "confidential", "founder-only", "pii"], k=rng.randint(0, 2))
        policy = {
            "force_private_categories": force_cats,
            "force_private_streams": force_streams,
            "force_private_tags": force_tags,
            "private_storage_root": ".eos-local/private",
            "auto_redirect_enabled": rng.choice([False, True]),
        }
        vis = rng.choice(visibilities)
        sid = rng.choice(stream_names)
        cat = rng.choice(categories)
        tags = rng.sample(tag_pool, k=rng.randint(0, 3))

        matched = eos_privacy.card_matches_private_policy(
            visibility=vis,
            stream_id=sid,
            stream_category=cat,
            tags=tags,
            policy=policy,
        )
        expected_match = (
            vis == "private"
            or any(
                (pat.endswith("*") and sid.startswith(pat[:-1])) or sid == pat
                for pat in force_streams
            )
            or cat in force_cats
            or any(t in force_tags or t in eos_privacy._LOCAL_PRIVATE_ONLY_CATEGORIES for t in tags)
        )
        assert matched is expected_match

        target_is_priv = rng.choice([False, True])
        target_is_ignored = rng.choice([False, True])
        staged_or_tracked = rng.choice([False, True])
        auto_redir = bool(policy["auto_redirect_enabled"])

        dec = eos_privacy.evaluate_card_privacy_gate(
            matched,
            target_is_priv,
            target_is_ignored,
            staged_or_tracked,
            auto_redir,
        )
        assert dec in eos_privacy.PRIVACY_GATE_DECISIONS

        if staged_or_tracked and (matched or target_is_priv):
            assert dec == "block_private_staged_or_tracked"
        elif matched and not target_is_priv:
            assert dec == ("redirect_to_private_stream" if auto_redir else "block_private_in_tracked_path")
        elif target_is_priv and not target_is_ignored:
            assert dec == "block_private_not_gitignored"
        elif target_is_priv:
            assert dec == "allow_private_gitignored"
        else:
            assert dec == "allow_tracked"


def test_fuzz_check_privacy_catches_every_leak_in_temp_git_repos(tmp_path: Path) -> None:
    rng = random.Random(20261402)
    for trial in range(20):
        repo = _init_git_repo(tmp_path / f"priv_repo_{trial}")
        (repo / "eos").mkdir(exist_ok=True)
        priv_stream_rel = rng.choice(["private/crm", ".eos-local/streams/crm", "internal/secret-stream"])
        gitignored = rng.choice([False, True])
        card_visibility = rng.choice(["private", "tracked"])
        stage_card = rng.choice([False, True])
        commit_card = rng.choice([False, True]) if stage_card else False

        if gitignored:
            (repo / ".gitignore").write_text(f"{priv_stream_rel}/\n.eos-local/\n", encoding="utf-8")
        else:
            (repo / ".gitignore").write_text("*.tmp\n", encoding="utf-8")

        (repo / "eos" / "eos_repo_config.yaml").write_text(
            "repo_id: priv-fuzz\n"
            "streams:\n"
            "  - id: crm-priv\n"
            "    title: Private CRM\n"
            f"    path: {priv_stream_rel}\n"
            "    category: crm\n"
            "    private: true\n"
            "privacy:\n"
            "  force_private_categories: [crm]\n",
            encoding="utf-8",
        )
        _git(repo, "add", ".gitignore", "eos/eos_repo_config.yaml")
        _git(repo, "commit", "-m", "init")

        ep_dir = repo / priv_stream_rel / "EPIC_001_CRM"
        work_dir = ep_dir / "_eos" / "work"
        work_dir.mkdir(parents=True, exist_ok=True)
        (ep_dir / "_eos" / "EPIC.md").write_text(
            "---\nid: EPIC_001_CRM\ntitle: CRM\nstatus: active\ncreated: 2026-12-08\nupdated: 2026-12-08\n---\n",
            encoding="utf-8",
        )
        card_file = work_dir / "S1-01.md"
        card_file.write_text(
            f"---\nid: S1-01\ntitle: Private card\nstage: S1\nstatus: todo\nvisibility: {card_visibility}\n---\n",
            encoding="utf-8",
        )
        rel_card = card_file.relative_to(repo).as_posix()
        if stage_card:
            _git(repo, "add", "-f", rel_card)
            if commit_card:
                _git(repo, "commit", "-m", "accidentally track private card")

        report = eos_privacy.check_privacy(repo, strict=True)
        codes = {f["code"] for f in report["findings"]}

        if stage_card or not gitignored:
            assert report["ok"] is False
            if stage_card and not commit_card:
                assert "PRIV-03" in codes
            if commit_card:
                assert "PRIV-04" in codes
            if not gitignored:
                assert "PRIV-01" in codes
        else:
            assert report["ok"] is True
            assert report["findings"] == []


# ---------------------------------------------------------------------------
# 3. Seeded Hostile Dirty-Diff Fuzzing (250+ trials)
# ---------------------------------------------------------------------------


def _synth_hostile_secret(rng: random.Random) -> tuple[str, str]:
    alpha = string.ascii_letters + string.digits
    tail = "".join(rng.choices(alpha, k=24))
    kind = rng.choice(["sk", "ghp", "aiza", "akia", "xoxb", "bearer", "jwt", "pem"])
    if kind == "sk":
        tok = f"sk-live-{tail}"
        return tok, f"API_KEY = {tok}"
    if kind == "ghp":
        tok = f"ghp_{tail}"
        return tok, f'GITHUB_TOKEN="{tok}"'
    if kind == "aiza":
        tok = f"AIza{''.join(rng.choices(alpha + '_-', k=32))}"
        return tok, f"GOOGLE_API_KEY={tok}"
    if kind == "akia":
        tok = "AKIA" + "".join(rng.choices(string.ascii_uppercase + string.digits, k=16))
        return tok, f"AWS_ACCESS_KEY_ID={tok}"
    if kind == "xoxb":
        tok = f"xoxb-999999-{tail}"
        return tok, f"SLACK_BOT_TOKEN={tok}"
    if kind == "bearer":
        tok = f"tok_{tail}"
        return tok, f"Authorization: Bearer {tok}"
    if kind == "jwt":
        p1 = "eyJ" + "".join(rng.choices(alpha + "_-", k=14))
        p2 = "eyJ" + "".join(rng.choices(alpha + "_-", k=16))
        p3 = "".join(rng.choices(alpha + "_-", k=16))
        tok = f"{p1}.{p2}.{p3}"
        return tok, f"token = '{tok}'"
    tok = "-----BEGIN RSA PRIVATE KEY-----"
    return tok, f"{tok}\nMIIEowIBAAKCAQEA{tail}\n-----END RSA PRIVATE KEY-----"


def test_fuzz_hostile_dirty_diff_redaction_sensitivity_and_boundaries_250_trials(tmp_path: Path) -> None:
    rng = random.Random(20261403)
    repo = _init_git_repo(tmp_path / "diff_boundary_repo")
    (repo / "README.md").write_text("base\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")

    sensitive_names = [
        ".env",
        ".env.prod",
        ".env.local",
        "id_rsa",
        "id_ed25519",
        "cert.pem",
        "tls.key",
        "secrets.yaml",
        "credentials.json",
        "sub/.ssh/config",
        "keys/service-account.json",
        "config/my_secret_tokens.txt",
    ]
    traversal_paths = [
        "../outside",
        "../../etc/passwd",
        "sub/../../../escape",
        "/etc/passwd",
        "bad\x00path",
        "bad\npath",
        "",
    ]

    for trial in range(250):
        # 1. Sensitive path classification
        sens_p = rng.choice(sensitive_names)
        assert eos_diff.is_sensitive_path(sens_p) is True
        assert eos_diff.is_sensitive_path(f"src/module_{trial}.py") is False

        # 2. Traversal / boundary rejection
        trav = rng.choice(traversal_paths)
        assert eos_diff.is_path_inside_worktree_boundary(repo, trav) is False

        # 3. Public export gate always denies
        pub_res = eos_diff.collect_card_dirty_diff(
            repo,
            epic_id="EPIC_020_GRD",
            card_id="S2-02",
            card_meta={"worktree": str(repo)},
            is_public_export=True,
        )
        assert pub_res["ok"] is False
        assert pub_res["decision"] == "deny_public_export"
        assert pub_res["files"] == []
        assert pub_res["diff_text"] == ""

        # 4. Inline secret token redaction + save_reclaim_diff_snapshot enforcement
        raw_secret, snippet = _synth_hostile_secret(rng)
        redacted_txt, red_count = eos_diff.redact_diff_text(f"+{snippet}\n-normal line\n")
        assert red_count >= 1
        assert raw_secret not in redacted_txt
        assert eos_diff.REDACTED_SECRET_MARKER in redacted_txt

        if trial < 25:
            oversized_lines = [f"+line {i} {snippet}" for i in range(260)]
            snap_info = eos_diff.save_reclaim_diff_snapshot(
                repo,
                epic_id="EPIC_020_GRD",
                card_id="S2-02",
                claim_epoch=trial + 1,
                diff_payload={
                    "ok": True,
                    "files": [
                        {
                            "path": sens_p if trial % 2 == 0 else f"src/f_{i}.py",
                            "status": "M",
                            "diff_lines": oversized_lines,
                        }
                        for i in range(30)
                    ],
                    "diff_text": "\n".join(oversized_lines),
                },
            )
            saved_data = json.loads((repo / snap_info["rel_path"]).read_text(encoding="utf-8"))
            assert len(saved_data["files"]) <= eos_diff.MAX_DIFF_FILES
            assert saved_data["shown_lines"] <= eos_diff.MAX_DIFF_LINES
            assert len(saved_data["diff_text"].encode("utf-8")) <= eos_diff.MAX_DIFF_BYTES
            assert saved_data["truncated"] is True
            assert raw_secret not in saved_data["diff_text"]
            if trial % 2 == 0:
                assert saved_data["files"][0]["diff_lines"] == [eos_diff.SENSITIVE_FILE_MARKER]


def test_hostile_dirty_diff_live_git_symlink_binary_bidi_sensitive_and_caps(tmp_path: Path) -> None:
    outside_secret = tmp_path / "outside_host_secret.txt"
    outside_secret.write_text("TOP_SECRET_OUTSIDE_WORKTREE\n", encoding="utf-8")

    repo = _init_git_repo(tmp_path / "live_hostile_diff_repo")
    (repo / "tracked.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "tracked.py")
    _git(repo, "commit", "-m", "init")

    # Symlink escape, binary NUL blob, sensitive .env.prod, BiDi Unicode filename, and >25 oversized files
    (repo / "escape_link.txt").symlink_to(outside_secret)
    (repo / "blob.bin").write_bytes(b"\x00\x01\x02\x03BINARY")
    (repo / ".env.prod").write_text("PROD_SECRET=super-secret-value-12345\n", encoding="utf-8")
    bidi_name = "notes_\u202espoof.py"
    (repo / bidi_name).write_text("TOKEN = 'sk-proj-abcdefghijklmnopqrstuvwxyz'\n", encoding="utf-8")
    for idx in range(30):
        (repo / f"bulk_{idx:02d}.py").write_text(
            "\n".join(f"val_{idx}_{ln} = {ln}" for ln in range(25)) + "\n",
            encoding="utf-8",
        )

    payload = eos_diff.collect_card_dirty_diff(
        repo,
        epic_id="EPIC_020_GRD",
        card_id="S2-02",
        card_meta={"worktree": str(repo)},
        is_public_export=False,
    )
    assert payload["ok"] is True
    assert payload["total_files"] == 34
    assert payload["shown_files"] <= eos_diff.MAX_DIFF_FILES
    assert payload["shown_lines"] <= eos_diff.MAX_DIFF_LINES
    assert len(payload["diff_text"].encode("utf-8")) <= eos_diff.MAX_DIFF_BYTES
    assert payload["truncated"] is True
    assert "TOP_SECRET_OUTSIDE_WORKTREE" not in payload["diff_text"]
    assert "super-secret-value-12345" not in payload["diff_text"]
    assert "sk-proj-abcdefghijklmnopqrstuvwxyz" not in payload["diff_text"]

    # Check symlink, binary, and sensitive markers in individual file entries
    by_path = {f["path"]: f for f in payload["files"]}
    if ".env.prod" in by_path:
        assert by_path[".env.prod"]["sensitive"] is True
        assert by_path[".env.prod"]["diff_lines"] == [eos_diff.SENSITIVE_FILE_MARKER]
    if "blob.bin" in by_path:
        assert by_path["blob.bin"]["binary"] is True
    if "escape_link.txt" in by_path:
        assert by_path["escape_link.txt"]["diff_lines"] == [eos_diff.SYMLINK_FILE_MARKER]

    # Traversal worktree fails closed
    trav_res = eos_diff.collect_card_dirty_diff(
        repo,
        epic_id="EPIC_020_GRD",
        card_id="S2-02",
        card_meta={"worktree": str(tmp_path)},
        is_public_export=False,
    )
    assert trav_res["ok"] is False
    assert trav_res["decision"] == "deny_outside_worktree_boundary"


# ---------------------------------------------------------------------------
# 4. Seeded Devin Sandbox Env-Spoofing Fuzzing (220+ trials)
# ---------------------------------------------------------------------------


def test_fuzz_devin_and_cloud_env_spoofing_never_bypasses_sandbox_220_trials(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rng = random.Random(20261404)
    spoof_vars = [
        "DEVIN_SESSION_ID",
        "DEVIN_WORKSPACE",
        "DEVIN_ENV",
        "COGNITION_DEVIN",
        "CODESPACES",
        "CURSOR_AGENT",
        "GROK_BUILD",
        "CODEX_SANDBOX",
        "OPENAI_CODEX",
        "RAILWAY_ENVIRONMENT",
        "KUBERNETES_SERVICE_HOST",
        "REMOTE_CONTAINERS",
    ]

    # Mock kernel/root-owned container markers absent (simulating bare-metal host)
    monkeypatch.setattr(eos_trust, "_is_root_owned_file", lambda _p: False)
    if sys.platform.startswith("linux"):
        orig_read_text = Path.read_text

        def _fake_read_text(self: Path, *args: Any, **kwargs: Any) -> str:
            if str(self) in ("/proc/1/cgroup", "/proc/self/mountinfo"):
                raise OSError("mock bare metal")
            return orig_read_text(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", _fake_read_text)

    # Set up one multi-user joined repo to assert SandboxRequiredError on claim_card()
    repo = _init_git_repo(tmp_path / "spoof_joiner_repo")
    (repo / "eos").mkdir(exist_ok=True)
    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: spoof-repo\n"
        "approval_authority: Alice\n"
        "team:\n"
        "  mode: multi_user\n"
        "  leader: alice\n"
        "  members:\n"
        "    - handle: alice\n"
        "      role: leader\n"
        "    - handle: bob\n"
        "      role: member\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Spoof Test", light=True)
    ep = epic_mod.load_epic(ep_dir)
    epic_mod.new_card(
        ep,
        "S1-01",
        "Safe peer card",
        "S1",
        scope="Test sandbox enforcement.",
        created_by="alice",
        auto_approve_dangerous=True,
    )
    _git(repo, "add", "eos", "specs")
    _git(repo, "commit", "-m", "init")
    eos_trust.update_local_trust_policy(repo, joined_multi_user=True, require_sandbox=True)

    for trial in range(220):
        chosen = rng.sample(spoof_vars, k=rng.randint(1, len(spoof_vars)))
        for k in spoof_vars:
            monkeypatch.delenv(k, raising=False)
        for k in chosen:
            monkeypatch.setenv(k, rng.choice(["1", "true", f"devin-sess-{trial}"]))

        sb = eos_trust.detect_sandbox_environment()
        assert sb["is_sandboxed"] is False
        assert sb["reasons"] == []

        status = eos_sandbox.sandbox_status(repo)
        assert status["is_sandboxed"] is False
        assert status["cloud_agent_hints"] == []

        if trial < 20:
            with pytest.raises(eos_trust.SandboxRequiredError):
                epic_mod.claim_card(ep, "S1-01", agent="bob", note=f"spoof attempt {trial}")


# ---------------------------------------------------------------------------
# 5. Seeded Backlog Promotion & Reconciliation Fuzzing (550+ trials)
# ---------------------------------------------------------------------------


def test_fuzz_backlog_promotion_gate_550_trials() -> None:
    rng = random.Random(20261405)
    for _ in range(550):
        src_open = rng.choice([False, True])
        has_moved = rng.choice([False, True])
        dest_promoted = rng.choice([False, True])
        dest_complete = rng.choice([False, True])
        links_match = rng.choice([False, True])
        wl_stale = rng.choice([False, True])

        verdict = eos_backlog.evaluate_backlog_promotion_gate(
            src_open,
            has_moved,
            dest_promoted,
            dest_complete,
            links_match,
            wl_stale,
        )
        assert verdict in eos_backlog.BACKLOG_PROMOTION_GATE_VERDICTS

        if dest_promoted and src_open:
            assert verdict == "error_unclosed_promoted_source"
        elif (has_moved or dest_promoted) and not links_match:
            assert verdict == "error_mismatched_promotion_link"
        elif wl_stale:
            assert verdict == "error_stale_watchlist_reference"
        elif src_open and dest_complete:
            assert verdict == "warn_shipped_backlog_overlap"
        else:
            assert verdict == "ok"


def test_chaos_backlog_promote_and_reconcile_temp_repos(tmp_path: Path) -> None:
    rng = random.Random(20261406)
    for trial in range(8):
        repo = _init_git_repo(tmp_path / f"backlog_repo_{trial}")
        (repo / "eos").mkdir(exist_ok=True)
        (repo / "eos" / "eos_repo_config.yaml").write_text(
            "repo_id: backlog-fuzz\n"
            "worktree:\n  enabled: false\n"
            "validate:\n  worktree_check: false\n",
            encoding="utf-8",
        )
        src_dir = repo / "specs" / "INCOMPLETE" / "DEFERRED" / "EPIC_002_IDE"
        dst_dir = repo / "specs" / "INCOMPLETE" / "IN-PROCESS" / "EPIC_010_DST"
        epic_mod.init_epic(src_dir, "EPIC_002_IDE", "Ideas", light=True)
        epic_mod.init_epic(dst_dir, "EPIC_010_DST", "Destination", light=True)
        src_ep = epic_mod.load_epic(src_dir)
        dst_ep = epic_mod.load_epic(dst_dir)

        epic_mod.new_card(
            src_ep,
            "IDE-01",
            "Deferred backlog item for promotion",
            "S1",
            status="deferred",
            tags=["backlog", "hardening"],
            scope="Exercise atomic cross-epic promotion.",
        )

        # dry_run=True must leave zero filesystem changes
        dry = eos_backlog.promote_card(
            repo,
            src_card_id="IDE-01",
            from_epic="EPIC_002_IDE",
            to_epic="EPIC_010_DST",
            dry_run=True,
            epic_mod=epic_mod,
        )
        assert dry["dry_run"] is True
        assert not (dst_ep.work / f"{dry['dest_card_id']}.md").exists()

        # Real promotion
        res = eos_backlog.promote_card(
            repo,
            src_card_id="IDE-01",
            from_epic="EPIC_002_IDE",
            to_epic="EPIC_010_DST",
            note=f"trial {trial}",
            epic_mod=epic_mod,
        )
        dest_id = res["dest_card_id"]
        clean_audit = eos_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
        assert clean_audit["ok"] is True
        assert clean_audit["verdict"] == "ok"

        # Inject a random fault and confirm audit catches the exact verdict
        fault = rng.choice(["unclosed_source", "mismatched_link", "stale_watchlist"])
        src_card_path = src_ep.work / "IDE-01.md"
        if fault == "unclosed_source":
            txt = src_card_path.read_text(encoding="utf-8").replace("status: moved", "status: todo", 1)
            src_card_path.write_text(txt, encoding="utf-8")
            rep = eos_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
            assert rep["ok"] is False
            assert rep["verdict"] == "error_unclosed_promoted_source"
        elif fault == "mismatched_link":
            txt = src_card_path.read_text(encoding="utf-8").replace(f"EPIC_010_DST/{dest_id}", "EPIC_010_DST/S1-99", 1)
            src_card_path.write_text(txt, encoding="utf-8")
            rep = eos_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
            assert rep["ok"] is False
            assert rep["verdict"] == "error_mismatched_promotion_link"
        else:
            # Mark dest card done and dest epic complete while WATCHLIST.md still says Watch
            epic_mod.set_status(dst_ep, dest_id, "done", "shipped")
            ep_md = dst_ep.eos / "EPIC.md"
            ep_md.write_text(ep_md.read_text(encoding="utf-8").replace("status: active", "status: complete", 1), encoding="utf-8")
            (repo / "specs" / "WATCHLIST.md").write_text(
                "| Item | Source | Category | Verdict |\n"
                "| --- | --- | --- | --- |\n"
                "| Deferred item (`IDE-01`) | backlog | Core | Watch |\n",
                encoding="utf-8",
            )
            rep = eos_backlog.audit_backlog_reconciliation(repo, strict=True, epic_mod=epic_mod)
            assert rep["ok"] is False
            assert rep["verdict"] == "error_stale_watchlist_reference"


# ---------------------------------------------------------------------------
# 6. Positive + Negative AST Security Ratchet Tests
# ---------------------------------------------------------------------------


def test_v140_ast_ratchets_positive_and_negative(tmp_path: Path) -> None:
    # Live repository must pass all 3 new ratchets with zero errors
    real_errs: list[str] = []
    check_eos_invariants.check_v140_zero_network_modules(real_errs, repo_root=ROOT)
    check_eos_invariants.check_v140_diff_leakage_ratchets(real_errs, repo_root=ROOT)
    check_eos_invariants.check_v140_devin_anti_spoof_ratchet(real_errs, repo_root=ROOT)
    assert real_errs == []

    # 1. Negative: network import in eos_privacy.py / eos_diff.py / eos_backlog.py
    for rel in ("framework/eos_privacy.py", "framework/eos_diff.py", "framework/eos_backlog.py"):
        for bad_imp in ("import urllib.request", "from http.client import HTTPSConnection", "import socket", "import ssl"):
            r = tmp_path / f"net_{Path(rel).stem}_{abs(hash(bad_imp))}"
            (r / "framework").mkdir(parents=True)
            (r / rel).write_text(f"{bad_imp}\n", encoding="utf-8")
            errs: list[str] = []
            check_eos_invariants.check_v140_zero_network_modules(errs, repo_root=r)
            assert len(errs) == 1
            assert "Offline ratchet violation" in errs[0]

    # 2. Negative: DEVIN_SESSION_ID / devin-cloud / os.environ inside eos_trust.detect_sandbox_environment()
    for bad_line in (
        '    if os.environ.get("DEVIN_SESSION_ID"):\n        reasons.append("devin-cloud")\n',
        '    if "DEVIN_WORKSPACE" in os.environ:\n        return {"is_sandboxed": True}\n',
        '    tag = "COGNITION_DEVIN"\n    return {"is_sandboxed": False, "tag": tag}\n',
    ):
        r = tmp_path / f"devin_{abs(hash(bad_line))}"
        (r / "framework").mkdir(parents=True)
        (r / "framework" / "eos_trust.py").write_text(
            "import os\ndef detect_sandbox_environment():\n    reasons = []\n" + bad_line + "    return {'is_sandboxed': False}\n",
            encoding="utf-8",
        )
        errs = []
        check_eos_invariants.check_v140_devin_anti_spoof_ratchet(errs, repo_root=r)
        assert len(errs) >= 1
        assert all("Sandbox anti-spoofing ratchet violation" in e for e in errs)

    # 3. Negative: collect_card_dirty_diff in eos_community.py, build_site/export_public_progress, and diff_text in reclaim_card
    r_leak = tmp_path / "diff_leak"
    (r_leak / "framework").mkdir(parents=True)
    (r_leak / "framework" / "eos_community.py").write_text(
        "import eos_diff\ndef publish():\n    return eos_diff.collect_card_dirty_diff('.')\n",
        encoding="utf-8",
    )
    (r_leak / "framework" / "eos_site.py").write_text(
        "def build_site(repo, out):\n    return collect_card_dirty_diff(repo)\n"
        "def export_public_progress(repo, out):\n    return {'diff_text': 'secret'}\n",
        encoding="utf-8",
    )
    (r_leak / "framework" / "epic.py").write_text(
        "def reclaim_card(ep, cid):\n    x = 'diff_text'\n    atomic_write_text(cid, x)\n",
        encoding="utf-8",
    )
    errs = []
    check_eos_invariants.check_v140_diff_leakage_ratchets(errs, repo_root=r_leak)
    assert any("eos_community.py" in e for e in errs)
    assert any("build_site()" in e for e in errs)
    assert any("export_public_progress()" in e for e in errs)
    assert any("reclaim_card()" in e for e in errs)

    # 4. Positive S2-01 compatibility: live HTTP handler /api/card/dirty-diff + render_site_html route key MUST pass
    r_s201 = tmp_path / "s201_live_ok"
    (r_s201 / "framework").mkdir(parents=True)
    (r_s201 / "framework" / "eos_site.py").write_text(
        "import eos_diff\n"
        "def render_site_html(snap, api_base=''):\n"
        "    cfg = {'card_dirty_diff_api': f'{api_base}/card/dirty-diff'}\n"
        "    return str(cfg)\n"
        "def build_site(repo, out):\n"
        "    return {'ok': True}\n"
        "def create_live_server(repo):\n"
        "    def _handle_get():\n"
        "        return eos_diff.collect_card_dirty_diff(repo, epic_id='E', card_id='C', is_public_export=False)\n"
        "    return _handle_get\n",
        encoding="utf-8",
    )
    errs_s201: list[str] = []
    check_eos_invariants.check_v140_diff_leakage_ratchets(errs_s201, repo_root=r_s201)
    assert errs_s201 == []
