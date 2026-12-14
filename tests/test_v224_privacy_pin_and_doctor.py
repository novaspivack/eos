"""Tests for SwarmCNS v2.2.4 privacy pin scoping (INB-20261214-003) & modern cns hints (INB-20261214-007)."""

from __future__ import annotations

import json
import os
import site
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

import cns_config  # noqa: E402
import cns_doctor  # noqa: E402
import cns_privacy  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_HOME", raising=False)
    monkeypatch.delenv("EOS_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    streams.clear_caches()
    epic_mod.clear_path_caches()
    return fake_home


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _run_cns(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    epic_cli = repo / "cns" / "epic.py"
    if not epic_cli.is_file():
        epic_cli = FRAMEWORK / "epic.py"
    return subprocess.run(
        [sys.executable, str(epic_cli), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )


def _init_git_repo(tmp_path: Path, name: str = "repo", *, remote_url: str | None = None) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Sample Repo\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    if remote_url:
        _git(repo, "remote", "add", "origin", remote_url)
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "initial commit")
    return repo


# ---------------------------------------------------------------------------
# 1. INB-20261214-003: GrokBot exact repro & non-privacy config additions
# ---------------------------------------------------------------------------


def test_inb_20261214_003_grokbot_repro_streams_block_preserves_privacy_pin(tmp_path: Path) -> None:
    """Adding streams: / operational blocks to cns_repo_config.yaml after cns init must not break pin."""
    repo = _init_git_repo(tmp_path, "grokbot_repro")

    # 1. cns init --repo . --yes (fresh local_only repo, pinned at init)
    proc_init = subprocess.run(
        [sys.executable, str(FRAMEWORK / "epic.py"), "init", "--repo", str(repo), "--yes"],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_init.returncode == 0, f"stdout={proc_init.stdout}\nstderr={proc_init.stderr}"

    pin_before = cns_privacy.verify_repo_privacy_pin(repo)
    assert pin_before["valid"] is True
    assert pin_before["pinned"] is True
    assert pin_before["repo_posture"] == "local_only"
    sha_before = pin_before["privacy_policy_sha256"]

    # 2. Append streams: and unrelated non-privacy config blocks without touching privacy:
    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_doc = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert isinstance(cfg_doc, dict)
    cfg_doc["streams"] = [
        {
            "id": "epics",
            "title": "Epics",
            "kind": "epic_stream",
            "category": "epics",
            "path": "specs",
            "card_id_prefix": "APP",
            "skeptic_policy": "inherit",
        },
        {
            "id": "ideas",
            "title": "Ideas",
            "kind": "epic_stream",
            "category": "ideas",
            "path": "ideas",
            "private": False,
        },
    ]
    cfg_doc["stream_settings"] = {"epics": {"card_id_prefix": "APP", "skeptic_policy": "skip_non_code"}}
    cfg_doc["modules"] = ["doctor", "streams"]
    cfg_doc["orchestrator"] = {"enabled": False}
    cfg_doc["routing"] = {"default_tier": "fast"}
    cfg_doc["autopilot"] = {"enabled": False}
    cfg_doc["housekeeping"] = {"auto_gc": False}
    cfg_doc["card_id_prefix"] = "APP"
    cfg_doc["card_id_prefixes"] = ["APP"]
    cfg_path.write_text(yaml.safe_dump(cfg_doc, sort_keys=False), encoding="utf-8")

    # 3. verify_repo_privacy_pin passes with identical canonical hash
    pin_after = cns_privacy.verify_repo_privacy_pin(repo)
    assert pin_after["valid"] is True, pin_after
    assert pin_after["privacy_policy_sha256"] == sha_before

    # 4. Real CLI commands `cns new` and `cns doctor` succeed with zero privacy-pin errors
    existing_epics = sorted((repo / "specs").glob("EPIC_*"))
    starter_ep = existing_epics[0] if existing_epics else (repo / "specs" / "EPIC_001_STR")
    if not (starter_ep / "_cns" / "EPIC.md").is_file():
        epic_mod.init_epic(starter_ep, "EPIC_001_STR", "Starter", light=True)

    proc_new = _run_cns(
        repo,
        "new",
        "--epic",
        str(starter_ep),
        "--auto-id",
        "--stage",
        "S1",
        "--title",
        "Verify pin after streams edit",
        "--scope",
        "Check pin",
        "--acceptance",
        "Pin valid",
    )
    assert proc_new.returncode == 0, f"stdout={proc_new.stdout}\nstderr={proc_new.stderr}"
    assert "Privacy pin mismatch" not in proc_new.stderr

    proc_doc = _run_cns(repo, "doctor", "--repo", str(repo), "--no-global", "--json")
    assert proc_doc.returncode == 0, f"stdout={proc_doc.stdout}\nstderr={proc_doc.stderr}"
    doc_payload = json.loads(proc_doc.stdout)
    assert not any(
        f.get("category") in ("privacy_pin_tampered", "privacy_leak") and "Privacy pin mismatch" in str(f.get("summary", ""))
        for f in doc_payload.get("findings") or []
    )


# ---------------------------------------------------------------------------
# 2. Security negative tests: privacy tamper MUST still fail closed
# ---------------------------------------------------------------------------


def test_privacy_pin_still_fails_closed_on_posture_policy_or_private_stream_tamper(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "tamper_repo", remote_url="https://github.com/example/app.git")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.cns-site/\n", encoding="utf-8")

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    base_cfg: dict[str, Any] = {
        "privacy": {
            "repo_posture": "public",
            "default_card_visibility": "public",
            "private_storage_root": ".cns-local/private",
            "enforce_private_gitignore": True,
            "allow_public_tracking_of_private_streams": False,
            "hard_never_commit_patterns": ["secret"],
            "strict_pinning": True,
            "auto_redirect_enabled": False,
            "force_private_categories": ["crm"],
        },
        "streams": [
            {
                "id": "vault",
                "kind": "epic_stream",
                "path": ".cns-local/streams/vault",
                "category": "crm",
                "private": True,
            }
        ],
    }
    cfg_path.write_text(yaml.safe_dump(base_cfg, sort_keys=False), encoding="utf-8")
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human", update_config=False)
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # (a) Mutating privacy.repo_posture public -> local_only fails closed & uses modern cns hints
    tampered_posture = yaml.safe_load(yaml.safe_dump(base_cfg))
    tampered_posture["privacy"]["repo_posture"] = "local_only"
    cfg_path.write_text(yaml.safe_dump(tampered_posture, sort_keys=False), encoding="utf-8")

    pin_res = cns_privacy.verify_repo_privacy_pin(repo)
    assert pin_res["valid"] is False
    assert pin_res["reason"] == "deny_policy_pin_tampered"
    assert "Privacy pin mismatch" in pin_res["message"]
    assert "cns privacy posture --set" in pin_res["message"]
    assert "eos privacy posture" not in pin_res["message"]

    priv_rep = cns_privacy.check_privacy(repo, strict=True)
    assert priv_rep["ok"] is False
    priv00 = [f for f in priv_rep["findings"] if f["code"] == "PRIV-00"]
    assert priv00
    assert priv00[0]["path"] == ".cns-local/privacy_policy.yaml"
    assert "cns/cns_repo_config.yaml" in priv00[0]["remediation"]
    assert "cns privacy posture --set" in priv00[0]["remediation"]
    assert "eos privacy posture" not in priv00[0]["remediation"]
    assert ".eos-local/" not in priv00[0]["path"]

    doc_rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    doc11_pin = [
        f for f in doc_rep["findings"]
        if f["code"] == "DOC-11" and (f.get("details") or {}).get("decision") == "deny_policy_pin_tampered"
    ]
    assert doc11_pin
    assert doc11_pin[0]["path"] == ".cns-local/privacy_policy.yaml"
    assert "cns/cns_repo_config.yaml" in doc11_pin[0]["recommendation"]
    assert "cns privacy posture --set" in doc11_pin[0]["recommendation"]
    assert "eos privacy posture" not in doc11_pin[0]["recommendation"]

    # (b) Weakening any privacy.* subkey without touching repo_posture fails closed
    for field_name, mutated_val in (
        ("strict_pinning", False),
        ("enforce_private_gitignore", False),
        ("allow_public_tracking_of_private_streams", True),
        ("default_card_visibility", "repo_private"),
        ("private_storage_root", "public/leaks"),
        ("force_private_categories", []),
        ("hard_never_commit_patterns", []),
    ):
        tampered_sub = yaml.safe_load(yaml.safe_dump(base_cfg))
        tampered_sub["privacy"][field_name] = mutated_val
        cfg_path.write_text(yaml.safe_dump(tampered_sub, sort_keys=False), encoding="utf-8")
        res_sub = cns_privacy.verify_repo_privacy_pin(repo)
        assert res_sub["valid"] is False, f"Weakening privacy.{field_name} did not fail closed!"
        assert res_sub["reason"] == "deny_policy_pin_tampered"

    # (c) Flipping an existing private: true stream to private: false fails closed
    tampered_stream = yaml.safe_load(yaml.safe_dump(base_cfg))
    tampered_stream["streams"][0]["private"] = False
    cfg_path.write_text(yaml.safe_dump(tampered_stream, sort_keys=False), encoding="utf-8")
    res_flip = cns_privacy.verify_repo_privacy_pin(repo)
    assert res_flip["valid"] is False
    assert res_flip["reason"] == "deny_policy_pin_tampered"
    assert "Privacy pin mismatch" in res_flip["message"]

    # (d) Flipping visibility: local_private -> public fails closed too
    vis_cfg = yaml.safe_load(yaml.safe_dump(base_cfg))
    del vis_cfg["streams"][0]["private"]
    vis_cfg["streams"][0]["visibility"] = "local_private"
    cfg_path.write_text(yaml.safe_dump(vis_cfg, sort_keys=False), encoding="utf-8")
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human", update_config=False)
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    vis_cfg["streams"][0]["visibility"] = "public"
    cfg_path.write_text(yaml.safe_dump(vis_cfg, sort_keys=False), encoding="utf-8")
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is False


# ---------------------------------------------------------------------------
# 3. Backwards compatibility with pre-existing legacy ledger pins
# ---------------------------------------------------------------------------


def test_legacy_v194_ledger_pin_backwards_compatibility(tmp_path: Path) -> None:
    """Existing repos pinned with the pre-v2.2.4 legacy sha256 keep working while privacy tampers still fail."""
    repo = _init_git_repo(tmp_path, "legacy_pin_repo", remote_url="https://github.com/example/legacy.git")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(".cns-local/\n", encoding="utf-8")

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_doc: dict[str, Any] = {
        "privacy": {"repo_posture": "public"},
        "streams": [
            {"id": "epics", "kind": "epic_stream", "category": "epics", "path": "specs"},
        ],
        "stream_settings": {"epics": {"skeptic_policy": "inherit"}},
    }
    cfg_path.write_text(yaml.safe_dump(cfg_doc, sort_keys=False), encoding="utf-8")

    # Simulate an existing ~/.cns/repo_privacy_ledger.json written by SwarmCNS <= v2.2.3
    legacy_sha = cns_privacy._compute_legacy_v194_privacy_policy_sha256(repo)
    assert legacy_sha != cns_privacy.compute_privacy_policy_sha256(repo)
    ledger_path = cns_privacy._default_ledger_path(None)
    cns_privacy._write_out_of_band_json(
        ledger_path,
        {
            "schema_version": 1,
            "updated_at_utc": "2026-12-13T00:00:00Z",
            "repos": {
                str(repo.resolve()): {
                    "repo_root": str(repo.resolve()),
                    "repo_posture": "public",
                    "privacy_policy_sha256": legacy_sha,
                    "pinned_by": "human",
                    "pinned_at_utc": "2026-12-13T00:00:00Z",
                }
            },
        },
        label="repo_privacy_ledger.json",
    )

    # Unmodified legacy-pinned repo verifies valid
    ok_res = cns_privacy.verify_repo_privacy_pin(repo)
    assert ok_res["valid"] is True, ok_res

    # Tampering privacy.repo_posture STILL fails closed!
    cfg_doc["privacy"]["repo_posture"] = "local_only"
    cfg_path.write_text(yaml.safe_dump(cfg_doc, sort_keys=False), encoding="utf-8")
    bad_res = cns_privacy.verify_repo_privacy_pin(repo)
    assert bad_res["valid"] is False
    assert bad_res["reason"] == "deny_policy_pin_tampered"


# ---------------------------------------------------------------------------
# 4. INB-20261214-007: Modern SwarmCNS cns branding in privacy & doctor hints
# ---------------------------------------------------------------------------


def test_modern_cns_branding_in_privacy_and_doctor_hints(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path, "branding_repo", remote_url="https://github.com/example/brand.git")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(".cns-local/\n.cns-board/\n.cns-site/\n", encoding="utf-8")

    cfg_path = repo / "cns" / "cns_repo_config.yaml"
    cfg_doc = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg_doc["privacy"] = {"repo_posture": "local_only", "strict_pinning": False}
    cfg_path.write_text(yaml.safe_dump(cfg_doc, sort_keys=False), encoding="utf-8")

    # Unpinned relaxed posture on remote repo -> PRIV-07 references cns/cns_repo_config.yaml & cns privacy posture --set
    rep = cns_privacy.check_privacy(repo, strict=False)
    priv07 = [f for f in rep["findings"] if f["code"] == "PRIV-07"]
    assert priv07
    assert priv07[0]["path"] == "cns/cns_repo_config.yaml"
    assert "cns privacy posture --set" in priv07[0]["remediation"]
    assert "eos privacy posture" not in priv07[0]["remediation"]

    # Private card in tracked path -> enforce_card_write_privacy & PRIV-02 suggest .cns-local/streams/ & cns privacy move
    ep_dir = repo / "specs" / "EPIC_001_CRM"
    epic_mod.init_epic(ep_dir, "EPIC_001_CRM", "CRM", light=True)
    with pytest.raises(cns_privacy.PrivacyPolicyError) as exc_info:
        cns_privacy.enforce_card_write_privacy(repo, epic_root=ep_dir, card_id="S1-01", visibility="private")
    err_msg = str(exc_info.value)
    assert ".cns-local/streams/" in err_msg
    assert "cns privacy move" in err_msg
    assert ".eos-local/" not in err_msg
    assert "eos privacy move" not in err_msg

    # Hook block prefers cns/epic.py and cns CLI before legacy eos fallbacks
    hook_block = cns_privacy._build_hook_block(repo)
    assert "cns/epic.py" in hook_block
    assert "command -v cns" in hook_block
    assert "SwarmCNS privacy hook" in hook_block

    # Doctor DOC-17 & DOC-15 & DOC-19 report .cns-local/ paths on a .cns-local/ repo
    local_dir = repo / ".cns-local"
    local_dir.mkdir(parents=True, exist_ok=True)
    ks_file = local_dir / "kill_switch.json"
    ks_file.write_text("{corrupt", encoding="utf-8")
    os.chmod(ks_file, 0o644)

    doc_rep = cns_doctor.run_doctor(repo, include_global=False, check_epics=False)
    doc17_paths = [f["path"] for f in doc_rep["findings"] if f["code"] == "DOC-17"]
    assert any(p == ".cns-local/kill_switch.json" for p in doc17_paths)
    assert not any(".eos-local/" in p for p in doc17_paths)
    doc17_recs = " ".join(f["recommendation"] for f in doc_rep["findings"] if f["code"] == "DOC-17")
    assert "cns/epic.py" in doc17_recs
    assert "eos/epic.py" not in doc17_recs

    # Legacy .eos-local/ + eos/ repo still resolves legacy paths dynamically via dual-read
    leg_repo = _init_git_repo(tmp_path, "legacy_dir_repo", remote_url="https://github.com/example/leg.git")
    (leg_repo / "eos").mkdir()
    (leg_repo / ".eos-local").mkdir()
    (leg_repo / ".gitignore").write_text(".eos-local/\n", encoding="utf-8")
    (leg_repo / "eos" / "cns_repo_config.yaml").write_text(
        "privacy:\n  repo_posture: local_only\n", encoding="utf-8"
    )
    leg_rep = cns_privacy.check_privacy(leg_repo, strict=False)
    leg_priv07 = [f for f in leg_rep["findings"] if f["code"] == "PRIV-07"]
    assert leg_priv07
    assert leg_priv07[0]["path"] == "eos/cns_repo_config.yaml"
    assert "cns privacy posture --set" in leg_priv07[0]["remediation"]


@pytest.mark.parametrize(
    "case_name,initial_privacy,initial_stream,mutated_stream",
    [
        (
            "triage_inbox_downgrade",
            {"repo_posture": "public"},
            {"id": "inbox", "kind": "triage_inbox", "path": ".cns-local/inbox"},
            {"id": "inbox", "kind": "epic", "path": ".cns-local/inbox"},
        ),
        (
            "repo_private_visibility_downgrade",
            {"repo_posture": "private_may_publish"},
            {"id": "internal_eng", "visibility": "repo_private", "path": "specs/internal"},
            {"id": "internal_eng", "visibility": "public", "path": "specs/internal"},
        ),
        (
            "local_private_only_category_downgrade",
            {"repo_posture": "public"},
            {"id": "founder_notes", "category": "founder-only", "path": ".cns-local/founder"},
            {"id": "founder_notes", "category": "engineering", "path": ".cns-local/founder"},
        ),
        (
            "scoped_private_department_downgrade",
            {"repo_posture": "public"},
            {"id": "support_desk", "category": "support", "path": ".cns-local/support"},
            {"id": "support_desk", "category": "engineering", "path": ".cns-local/support"},
        ),
        (
            "wildcard_force_private_category_downgrade",
            {"repo_posture": "public", "force_private_categories": ["fin*"]},
            {"id": "fin_ops", "category": "finance", "path": ".cns-local/finance"},
            {"id": "fin_ops", "category": "engineering", "path": ".cns-local/finance"},
        ),
    ],
)
def test_privacy_pin_detects_all_privacy_governing_stream_weakenings(
    tmp_path: Path,
    case_name: str,
    initial_privacy: dict[str, Any],
    initial_stream: dict[str, Any],
    mutated_stream: dict[str, Any],
) -> None:
    """Mutating triage_inbox, repo_private, founder-only, scoped departments, or wildcard categories must fail pin."""
    repo = _init_git_repo(tmp_path, f"pin_weaken_{case_name}")
    cfg_dir = repo / "cns"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "cns_repo_config.yaml"
    cfg_path.write_text(
        yaml.safe_dump({"privacy": initial_privacy, "streams": [initial_stream]}, sort_keys=False),
        encoding="utf-8",
    )
    cns_privacy.pin_repo_privacy_posture(
        repo,
        initial_privacy["repo_posture"],
        by="human",
        update_config=False,
    )
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    cfg_path.write_text(
        yaml.safe_dump({"privacy": initial_privacy, "streams": [mutated_stream]}, sort_keys=False),
        encoding="utf-8",
    )
    after = cns_privacy.verify_repo_privacy_pin(repo)
    assert after["valid"] is False, f"{case_name} unexpectedly passed pin verification: {after}"
    assert after["reason"] == "deny_policy_pin_tampered"

