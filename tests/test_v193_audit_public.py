"""End-to-end tests for EOS v1.9.3 Offline 5-Plane Publication Audit (S2-01)."""

from __future__ import annotations

import json
import os
import stat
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

import cns_init  # noqa: E402
import cns_privacy  # noqa: E402
import cns_publish_audit  # noqa: E402
import install as install_mod  # noqa: E402


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _init_clean_git_repo(
    tmp_path: Path,
    name: str = "pub_proj",
    *,
    author_name: str = "Maintainer",
    author_email: str = "maintainer@users.noreply.github.com",
    posture: str = "public",
    allowed_public_emails: list[str] | None = None,
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", author_name)
    _git(repo, "config", "user.email", author_email)
    _git(repo, "config", "commit.gpgsign", "false")
    install_mod.install(repo, with_starter=True)

    # Configure clean posture & optional allowed public emails
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_text = cfg_path.read_text(encoding="utf-8")
    extra_lines = [
        "",
        "privacy:",
        f"  repo_posture: {posture}",
    ]
    if allowed_public_emails:
        extra_lines.append("  allowed_public_emails:")
        for em in allowed_public_emails:
            extra_lines.append(f"    - {em}")
    cfg_path.write_text(cfg_text.rstrip("\n") + "\n" + "\n".join(extra_lines) + "\n", encoding="utf-8")

    (repo / ".gitignore").write_text("\n".join(cns_init.REQUIRED_GITIGNORE_ENTRIES) + "\n", encoding="utf-8")
    (repo / "README.md").write_text("# Clean Public Project\n\nOpen-source toolkit.\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial clean commit")
    return repo


def test_clean_public_repo_passes_and_is_strictly_readonly(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(
        tmp_path,
        allowed_public_emails=["security@public-example.org"],
    )
    (repo / "SECURITY.md").write_text(
        "# Security\n\nReport vulnerabilities to security@public-example.org.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "SECURITY.md")
    _git(repo, "commit", "-m", "docs: add SECURITY.md")

    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    status_before = _git(repo, "status", "--porcelain").stdout

    report = cns_publish_audit.run_publish_audit(repo, max_bytes=2 * 1024 * 1024)

    head_after = _git(repo, "rev-parse", "HEAD").stdout.strip()
    status_after = _git(repo, "status", "--porcelain").stdout
    assert head_after == head_before
    assert status_after == status_before == ""

    assert report["ok"] is True
    assert report["counts"]["P0"] == 0
    assert report["counts"]["P1"] == 0
    assert report["history_stats"]["unscanned_blobs"] == 0
    assert report["counts"]["P2"] == len(cns_publish_audit.PLANE5_HOSTING_SURFACES)
    assert report["repo_posture"] == "public"

    # Verify report written in .cns-local/ with 0o600 permissions
    rp = Path(str(report["report_path"]))
    assert rp.is_file()
    assert rp.parent.name == ".cns-local"
    if os.name != "nt":
        assert stat.S_IMODE(rp.stat().st_mode) == 0o600

    # Verify Plane 5 checklist & all 3 remediation paths in report & markdown
    assert report["planes"]["plane5_non_git_checklist"]["surfaces_count"] == 8
    for key in ("A", "B", "C"):
        assert report["remediation_paths"][key]["human_only"] is True
    md = rp.read_text(encoding="utf-8")
    assert "refs/pull/*" in md
    assert "git-filter-repo" in md
    assert "git checkout --orphan public-release" in md

    summary = cns_publish_audit.format_publish_audit_report(report)
    assert "P0=0" in summary
    assert "P1=0" in summary


def test_plane2_catches_deleted_historical_env_and_raw_secret_without_echo(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="hist_secret_proj")
    secret_val = "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz987654"
    env_file = repo / ".env"
    env_file.write_text(f"OPENAI_API_KEY={secret_val}\n", encoding="utf-8")
    _git(repo, "add", ".env")
    _git(repo, "commit", "-m", "oops committed env")

    # Delete .env in later commit so HEAD/working tree looks clean
    _git(repo, "rm", ".env")
    _git(repo, "commit", "-m", "remove .env")
    assert not env_file.exists()

    report = cns_publish_audit.run_publish_audit(repo)
    assert report["ok"] is False
    assert report["counts"]["P0"] >= 2

    p0_codes = {item["code"] for item in report["findings"]["P0"]}
    assert "HISTORICAL_CREDENTIAL_FILE" in p0_codes
    assert "HISTORICAL_RAW_SECRET" in p0_codes

    # CRITICAL: raw secret must NEVER appear in JSON dict or Markdown report
    serialized = json.dumps(report)
    assert secret_val not in serialized
    md = Path(str(report["report_path"])).read_text(encoding="utf-8")
    assert secret_val not in md
    summary = cns_publish_audit.format_publish_audit_report(report)
    assert secret_val not in summary


def test_plane2_catches_deleted_crm_and_internal_files_and_max_blobs_unscanned(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="hist_crm_proj")
    crm_card = repo / "specs" / "EPIC_002_CRM" / "_eos" / "work" / "CRM-001.md"
    crm_card.parent.mkdir(parents=True, exist_ok=True)
    crm_card.write_text("---\nid: CRM-001\ntitle: Partner Deal\n---\nCustomer deal notes.\n", encoding="utf-8")

    internal_doc = repo / "internal" / "strategy.md"
    internal_doc.parent.mkdir(parents=True, exist_ok=True)
    internal_doc.write_text("# Internal Strategy\nQ4 acquisition targets.\n", encoding="utf-8")

    _git(repo, "add", "specs/EPIC_002_CRM", "internal")
    _git(repo, "commit", "-m", "add private docs")
    _git(repo, "rm", "-r", "specs/EPIC_002_CRM", "internal")
    _git(repo, "commit", "-m", "delete private docs")

    full_report = cns_publish_audit.run_publish_audit(repo)
    assert full_report["ok"] is False
    assert full_report["counts"]["P1"] >= 2
    p1_paths = {item["path"] for item in full_report["findings"]["P1"]}
    assert "specs/EPIC_002_CRM/_eos/work/CRM-001.md" in p1_paths
    assert "internal/strategy.md" in p1_paths

    # Bounded max_blobs=1 reports unscanned_blobs > 0 as P2
    bounded_report = cns_publish_audit.run_publish_audit(repo, max_blobs=1, write_report=False)
    stats = bounded_report["history_stats"]
    assert stats["total_unique_blobs"] > 1
    assert stats["unscanned_blobs"] == stats["total_unique_blobs"] - 1
    p2_codes = {item["code"] for item in bounded_report["findings"]["P2"]}
    assert "UNSCANNED_HISTORY_BLOBS" in p2_codes

    # Bounded max_bytes=5 reports skipped_oversize_blobs > 0
    tiny_report = cns_publish_audit.run_publish_audit(repo, max_bytes=5, write_report=False)
    assert tiny_report["history_stats"]["skipped_oversize_blobs"] >= 1
    assert tiny_report["history_stats"]["unscanned_blobs"] >= 1


def test_plane1_catches_working_tree_leaks_and_respects_synthetic_fixtures(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="plane1_proj")

    # Synthetic fixture under tests/ should NOT trigger secret blocker
    synth_test = repo / "tests" / "test_mock_secrets.py"
    synth_test.parent.mkdir(parents=True, exist_ok=True)
    fake_tok = "sk-proj-" + "SyntheticTestToken123456789012"
    synth_test.write_text(f'DUMMY = "{fake_tok}"\n', encoding="utf-8")

    # Tracked key file -> P0
    key_file = repo / "deploy.key"
    key_file.write_text("not-a-real-key-header\n", encoding="utf-8")

    # Tracked local_private & repo_private cards -> P0 / P1
    work_dir = repo / "specs" / "EPIC_001_DEM" / "_eos" / "work"
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: Founder Secret Note\nvisibility: local_private\n---\nPrivate.\n",
        encoding="utf-8",
    )
    (work_dir / "S1-02.md").write_text(
        "---\nid: S1-02\ntitle: Internal Ops Note\nvisibility: repo_private\n---\nTeam only.\n",
        encoding="utf-8",
    )

    # Tracked STATE.md with OWNER_INBOX raw body leak -> P1
    state_md = repo / "specs" / "EPIC_001_DEM" / "_eos" / "STATE.md"
    state_md.write_text(
        "# State\n\n### Pending Owner Inbox (1)\n\n"
        "- **OI-20261210-120000-001** (directive): Call the board member at 5pm regarding NDA\n",
        encoding="utf-8",
    )

    # Tracked DECISIONS.md with confidential decision -> P1
    dec_md = repo / "specs" / "EPIC_001_DEM" / "_eos" / "DECISIONS.md"
    dec_md.write_text(
        "# Decisions\n\n## D-20261210-02 — Vendor NDA\n\n"
        "- **visibility:** repo_private\n- **decision:** Strictly confidential NDA pricing.\n",
        encoding="utf-8",
    )

    # Tracked WATCHLIST.md with internal URL -> P1
    wl_md = repo / "specs" / "WATCHLIST.md"
    wl_md.parent.mkdir(parents=True, exist_ok=True)
    wl_md.write_text(
        "# Watchlist\n\n| Item | URL |\n|---|---|\n| Internal Wiki | https://wiki.corp.internal/secret |\n",
        encoding="utf-8",
    )

    # Tracked cns_repo_config.yaml with unconfigured email -> P1
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8") + "\nnotify_email: founder@privatecorp.example\n",
        encoding="utf-8",
    )

    # Opaque binary -> P2
    pdf_path = repo / "assets" / "deck.pdf"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(b"%PDF-1.4\n\x00binary\n")

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add plane1 artifacts")

    report = cns_publish_audit.run_publish_audit(repo, write_report=False)
    assert report["ok"] is False

    p0_items = report["findings"]["P0"]
    p1_items = report["findings"]["P1"]
    p2_items = report["findings"]["P2"]

    assert all(item["path"] != "tests/test_mock_secrets.py" for item in (*p0_items, *p1_items))
    assert any(item["code"] == "CREDENTIAL_FILE_TRACKED" and item["path"] == "deploy.key" for item in p0_items)
    assert any(item["code"] == "LOCAL_PRIVATE_CARD_TRACKED" and item["path"].endswith("S1-01.md") for item in p0_items)

    p1_codes = {item["code"] for item in p1_items}
    assert "REPO_PRIVATE_CARD_TRACKED" in p1_codes
    assert "OWNER_INBOX_LEAK" in p1_codes
    assert "PRIVATE_DECISION_TRACKED" in p1_codes
    assert "WATCHLIST_SENSITIVE_ENTRY" in p1_codes
    assert "CONFIG_SENSITIVE_METADATA" in p1_codes

    assert any(item["code"] == "OPAQUE_BINARY_TRACKED" and item["path"] == "assets/deck.pdf" for item in p2_items)


def test_plane3_metadata_refs_emails_and_gitmodules(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(
        tmp_path,
        name="plane3_proj",
        author_name="Alice",
        author_email="alice@private-company.example",
    )
    # Commit with private path in commit message
    (repo / "notes.txt").write_text("Clean note.\n", encoding="utf-8")
    _git(repo, "add", "notes.txt")
    _git(repo, "commit", "-m", "sync from .eos-local/streams/crm")

    # Sensitive branch & tag
    _git(repo, "branch", "feat/crm-enterprise-leads")
    _git(repo, "tag", "v0.1-internal")

    # .gitmodules pointing to internal URL
    (repo / ".gitmodules").write_text(
        '[submodule "priv"]\n\tpath = vendor/priv\n\turl = https://git.corp.internal/org/priv.git\n',
        encoding="utf-8",
    )
    _git(repo, "add", ".gitmodules")
    _git(repo, "commit", "-m", "add submodule")

    report = cns_publish_audit.run_publish_audit(repo, write_report=False)
    assert report["ok"] is False

    p1_codes = {item["code"] for item in report["findings"]["P1"]}
    assert "COMMIT_MSG_PRIVATE_REF" in p1_codes
    assert "BRANCH_NAME_SENSITIVE" in p1_codes
    assert "TAG_NAME_SENSITIVE" in p1_codes
    assert "GITMODULES_INTERNAL_URL" in p1_codes

    p2_items = report["findings"]["P2"]
    email_signoff = [i for i in p2_items if i["code"] == "COMMIT_AUTHOR_EMAILS"]
    assert len(email_signoff) == 1
    assert "alice@private-company.example" in email_signoff[0]["details"]["emails"]


def test_plane4_priv06_local_home_paths_exceptions_and_pin_tamper(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="plane4_proj")
    ledger_file = tmp_path / "cns_global" / "repo_privacy_ledger.json"
    exc_file = tmp_path / "cns_global" / "privacy_exceptions.json"

    # Pin posture, then tamper with cns_repo_config.yaml without updating pin
    cns_privacy.pin_repo_privacy_posture(repo, "public", ledger_path=ledger_file)

    # Create gitignored private epic to test PRIV-06 reference from public card
    priv_epic = repo / ".eos-local" / "streams" / "EPIC_009_PRV"
    (priv_epic / "_eos" / "work").mkdir(parents=True, exist_ok=True)
    (priv_epic / "_eos" / "EPIC.md").write_text("---\nid: EPIC_009_PRV\nvisibility: private\n---\n", encoding="utf-8")

    # Public card with PRIV-06 reference
    pub_card = repo / "specs" / "EPIC_001_PUB" / "_eos" / "work" / "S1-01.md"
    pub_card.parent.mkdir(parents=True, exist_ok=True)
    (pub_card.parent.parent / "EPIC.md").write_text("---\nid: EPIC_001_PUB\n---\n", encoding="utf-8")
    pub_card.write_text(
        "---\nid: S1-01\ntitle: Public Card\nmoved_to: EPIC_009_PRV/PRV-001\n---\nSee EPIC_009_PRV.\n",
        encoding="utf-8",
    )

    # Tracked doc with local home path
    home_sample = "/Users/" + "alice/workspace/secret_notes.txt"
    doc_file = repo / "docs" / "SETUP.md"
    doc_file.parent.mkdir(parents=True, exist_ok=True)
    doc_file.write_text(f"# Setup\n\nOpen `{home_sample}` locally.\n", encoding="utf-8")

    # File with active human privacy exception
    exc_doc = repo / "docs" / "PARTNER_QUOTE.md"
    exc_doc.write_text("# Quote\n\nReviewed internal draft.\n", encoding="utf-8")
    cns_privacy.add_privacy_exception(
        repo,
        "docs/PARTNER_QUOTE.md",
        "confidential_prose",
        "Approved for public case study",
        exceptions_path=exc_file,
    )

    # Tamper repo config after pinning
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8").replace("repo_posture: public", "repo_posture: private_team"),
        encoding="utf-8",
    )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "add plane4 fixtures")

    report = cns_publish_audit.run_publish_audit(
        repo,
        exceptions_path=exc_file,
        ledger_path=ledger_file,
        write_report=False,
    )
    assert report["ok"] is False

    p1_codes = {item["code"] for item in report["findings"]["P1"]}
    assert "PRIV-06" in p1_codes
    assert "LOCAL_HOME_PATH" in p1_codes
    assert "POLICY_PIN_TAMPERED" in p1_codes

    p2_codes = {item["code"] for item in report["findings"]["P2"]}
    assert "ACTIVE_PRIVACY_EXCEPTION" in p2_codes
    assert report["planes"]["plane4_cross_boundary"]["active_exceptions_count"] == 1


def test_refuses_tracked_output_path(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="tracked_out_proj")
    with pytest.raises(cns_privacy.PrivacyPolicyError):
        cns_publish_audit.run_publish_audit(repo, output_path=repo / "README.md")


def test_cli_audit_public_and_privacy_audit_publish_strict(tmp_path: Path) -> None:
    clean_repo = _init_clean_git_repo(tmp_path, name="cli_clean")
    epic_py = ROOT / "framework" / "epic.py"

    # Strict audits fail closed on truncated history coverage, so raise the byte cap above the
    # installed runtime's largest blobs to prove a fully scanned clean repo passes.
    proc_ok = subprocess.run(
        [
            sys.executable,
            str(epic_py),
            "audit-public",
            "--repo",
            str(clean_repo),
            "--strict",
            "--max-bytes",
            "8000000",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0, proc_ok.stderr
    data_ok = json.loads(proc_ok.stdout)
    assert data_ok["ok"] is True
    assert data_ok["counts"]["P0"] == 0
    assert data_ok["counts"]["P1"] == 0
    assert Path(data_ok["report_path"]).is_file()

    # Now add a historical secret and verify `privacy audit-publish --strict` exits 1
    tok = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"
    (clean_repo / "leak.txt").write_text(f"token={tok}\n", encoding="utf-8")
    _git(clean_repo, "add", "leak.txt")
    _git(clean_repo, "commit", "-m", "commit token")
    _git(clean_repo, "rm", "leak.txt")
    _git(clean_repo, "commit", "-m", "remove token")

    proc_fail = subprocess.run(
        [sys.executable, str(epic_py), "privacy", "audit-publish", "--repo", str(clean_repo), "--strict", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_fail.returncode == 1
    data_fail = json.loads(proc_fail.stdout)
    assert data_fail["ok"] is False
    assert data_fail["counts"]["P0"] >= 1
    assert tok not in proc_fail.stdout


def test_non_git_dir_and_tracked_secret_and_commit_msg_secret(tmp_path: Path) -> None:
    # 1. Non-Git directory with a secret
    non_git = tmp_path / "plain_dir"
    non_git.mkdir()
    tok1 = "sk-ant-api03-" + "SecretNonGit1234567890abcd"
    (non_git / "app.py").write_text(f'KEY = "{tok1}"\n', encoding="utf-8")

    rep_ng = cns_publish_audit.run_publish_audit(non_git)
    assert rep_ng["is_git_repo"] is False
    assert rep_ng["ok"] is False
    assert rep_ng["counts"]["P0"] >= 1
    assert any(i["code"] == "RAW_SECRET_TRACKED" for i in rep_ng["findings"]["P0"])
    assert tok1 not in json.dumps(rep_ng)
    assert tok1 not in Path(str(rep_ng["report_path"])).read_text(encoding="utf-8")

    # 2. Git repo with secret in commit message + tracked sqlite binary
    repo = _init_clean_git_repo(tmp_path, name="commit_secret_proj")
    tok2 = "ghp_" + "CommitMsgLeakToken1234567890"
    (repo / "data.sqlite").write_bytes(b"SQLite format 3\x00")
    _git(repo, "add", "data.sqlite")
    _git(repo, "commit", "-m", f"debug with {tok2}")

    rep_git = cns_publish_audit.run_publish_audit(repo, max_bytes=2 * 1024 * 1024)
    assert rep_git["ok"] is False
    assert any(i["code"] == "COMMIT_MSG_SECRET" for i in rep_git["findings"]["P0"])
    assert any(i["code"] == "OPAQUE_BINARY_TRACKED" and i["path"] == "data.sqlite" for i in rep_git["findings"]["P2"])
    assert tok2 not in json.dumps(rep_git)
    assert tok2 not in Path(str(rep_git["report_path"])).read_text(encoding="utf-8")
    assert tok2 not in cns_publish_audit.format_publish_audit_report(rep_git)


def test_branch_and_tag_name_secret_redacted_in_json_and_md(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="ref_secret_proj")
    br_tok = "ghp_" + "BranchSecretToken1234567890abcd"
    tag_tok = "sk-proj-" + "TagSecretToken1234567890abcdef"
    _git(repo, "branch", f"feat/{br_tok}")
    _git(repo, "tag", f"rel-{tag_tok}")

    report = cns_publish_audit.run_publish_audit(repo)
    assert report["ok"] is False
    p0_codes = {item["code"] for item in report["findings"]["P0"]}
    assert "BRANCH_NAME_SECRET" in p0_codes
    assert "TAG_NAME_SECRET" in p0_codes

    serialized = json.dumps(report)
    md_text = Path(str(report["report_path"])).read_text(encoding="utf-8")
    summary = cns_publish_audit.format_publish_audit_report(report)
    for tok in (br_tok, tag_tok):
        assert tok not in serialized
        assert tok not in md_text
        assert tok not in summary

    br_finding = next(i for i in report["findings"]["P0"] if i["code"] == "BRANCH_NAME_SECRET")
    tag_finding = next(i for i in report["findings"]["P0"] if i["code"] == "TAG_NAME_SECRET")
    assert "[REDACTED]" in br_finding["path"]
    assert "[REDACTED]" in tag_finding["path"]


def test_intermediate_symlink_output_path_rejected_direct_and_cli(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="symlink_out_proj")
    outside_dir = tmp_path / "outside_escape"
    outside_dir.mkdir(parents=True, exist_ok=True)
    escape_link = repo / "escape_dir"
    escape_link.symlink_to(outside_dir, target_is_directory=True)

    # Direct API call with absolute path through intermediate symlink
    with pytest.raises(cns_privacy.PrivacyPolicyError):
        cns_publish_audit.run_publish_audit(repo, output_path=escape_link / "sub" / "audit.md")
    assert not (outside_dir / "sub" / "audit.md").exists()

    # Direct API call with relative path through intermediate symlink
    with pytest.raises(cns_privacy.PrivacyPolicyError):
        cns_publish_audit.run_publish_audit(repo, output_path="escape_dir/sub/audit.md")
    assert not (outside_dir / "sub" / "audit.md").exists()

    # CLI call must NOT pre-resolve --output before symlink check runs
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "framework" / "epic.py"),
            "audit-public",
            "--repo",
            str(repo),
            "--output",
            str(escape_link / "sub" / "cli_audit.md"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "symlink" in proc.stderr.lower()
    assert not (outside_dir / "sub" / "cli_audit.md").exists()


def test_remediation_commands_match_real_cli_and_no_drift(tmp_path: Path) -> None:
    repo = _init_clean_git_repo(tmp_path, name="remed_drift_proj", posture="private_team")
    _git(repo, "remote", "add", "origin", "https://github.com/example/private.git")

    report = cns_publish_audit.run_publish_audit(repo)
    assert report["ok"] is False
    serialized = json.dumps(report)
    md_text = Path(str(report["report_path"])).read_text(encoding="utf-8")

    assert "eos privacy pin" not in serialized
    assert "eos privacy pin" not in md_text
    assert "cns privacy posture --set" in serialized

    path_b_cmds = "\n".join(report["remediation_paths"]["B"]["commands"])
    assert "site export-public" in path_b_cmds
    assert " export-public " not in path_b_cmds.replace(" site export-public ", " ")


def test_failed_cat_file_batch_chunk_counted_and_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_clean_git_repo(tmp_path, name="cat_file_fail_proj")
    orig_run_git = cns_publish_audit._run_git

    def _fail_cat_file_batch(root_arg: Path, args: list[str], *, input_bytes: bytes | None = None, timeout: int = 30):
        if args[:2] == ["cat-file", "--batch"]:
            return subprocess.CompletedProcess(
                ["git", *args],
                128,
                stdout=b"",
                stderr=b"fatal: corrupt loose object",
            )
        return orig_run_git(root_arg, args, input_bytes=input_bytes, timeout=timeout)

    monkeypatch.setattr(cns_publish_audit, "_run_git", _fail_cat_file_batch)
    report = cns_publish_audit.run_publish_audit(repo, write_report=False)
    stats = report["history_stats"]
    assert stats["total_unique_blobs"] >= 1
    assert stats["unscanned_blobs"] == stats["total_unique_blobs"]

    p2_codes = {item["code"] for item in report["findings"]["P2"]}
    assert "HISTORY_BATCH_SCAN_FAILED" in p2_codes
    assert "UNSCANNED_HISTORY_BLOBS" in p2_codes
