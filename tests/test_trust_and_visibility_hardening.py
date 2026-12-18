"""Trust and visibility hardening: fail-closed visibility clamps, PATH-safe ssh-keygen, version-fallback ratchet."""

from __future__ import annotations

import logging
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

import check_cns_invariants as invariants  # noqa: E402
import cns_config  # noqa: E402
import cns_followon  # noqa: E402
import cns_privacy  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)

UNKNOWN_VISIBILITIES = ("bogus_tier", "PUBLICC", "world-readable", "123")


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])]))
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    streams.clear_caches()
    return fake_home


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


# ---------------------------------------------------------------------------
# 1. cns_followon: unknown visibility clamps fail-closed to local_private
# ---------------------------------------------------------------------------


def _followon_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "followon_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / ".gitignore").write_text(".cns-board/\n.cns-local/\n.eos-board/\n.eos-local/\n", encoding="utf-8")
    (repo / "cns").mkdir()
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "schema_version: 1\nstreams:\n  - id: core\n    path: specs/EPIC_001_COR\n    private: false\n",
        encoding="utf-8",
    )
    meta = repo / "specs" / "EPIC_001_COR" / "_cns"
    (meta / "work").mkdir(parents=True)
    (meta / "EPIC.md").write_text(
        "---\nid: EPIC_001_COR\ntitle: EPIC_001_COR\nstatus: active\nvisibility: public\n---\n\n# EPIC_001_COR\n",
        encoding="utf-8",
    )
    return repo


@pytest.mark.parametrize("raw", UNKNOWN_VISIBILITIES)
def test_followon_clamp_unknown_visibility_is_local_private(raw: str, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger=cns_followon.__name__):
        got = cns_followon._clamp_visibility_fail_closed(raw, context="unit")
    assert got == "local_private"
    assert got not in (None, "public")
    assert any("clamping fail-closed" in rec.getMessage() for rec in caplog.records)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("public", "public"),
        ("repo_private", "repo_private"),
        ("tracked", "repo_private"),
        ("local_private", "local_private"),
        ("private", "local_private"),
        (None, "public"),
        ("", "public"),
    ],
)
def test_followon_clamp_valid_visibility_unchanged_and_silent(
    raw: Any, expected: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger=cns_followon.__name__):
        assert cns_followon._clamp_visibility_fail_closed(raw, context="unit") == expected
    assert not caplog.records


def test_followon_max_visibility_never_downgrades_on_unknown() -> None:
    assert cns_followon._max_visibility("public", "bogus_tier") == "local_private"
    assert cns_followon._max_visibility("repo_private", "public") == "repo_private"
    assert cns_followon._max_visibility("public", None) == "public"


def test_untrusted_runner_followon_unknown_visibility_is_local_private(tmp_path: Path) -> None:
    repo = _followon_repo(tmp_path)
    res = cns_followon.ingest_untrusted_runner_followons(
        repo,
        [
            {"kind": "bug", "severity": "P1", "title": "Bad item visibility", "visibility": "bogus_tier"},
            {"kind": "bug", "severity": "P1", "title": "Valid repo private", "visibility": "repo_private"},
            {"kind": "bug", "severity": "P1", "title": "No visibility hint"},
        ],
        source_epic="EPIC_001_COR",
        created_by="runner-1",
    )
    by_title = {it["title"]: it for it in res["items"]}
    assert by_title["Bad item visibility"]["visibility"] == "local_private"
    assert by_title["Valid repo private"]["visibility"] == "repo_private"
    assert by_title["No visibility hint"]["visibility"] == "public"


def test_untrusted_runner_followon_unknown_stream_visibility_is_local_private(tmp_path: Path) -> None:
    repo = _followon_repo(tmp_path)
    res = cns_followon.ingest_untrusted_runner_followons(
        repo,
        [{"kind": "bug", "severity": "P2", "title": "Stream clamp"}],
        source_epic="EPIC_001_COR",
        stream_visibility="bogus_tier",
        created_by="runner-1",
    )
    assert [it["visibility"] for it in res["items"]] == ["local_private"]


# ---------------------------------------------------------------------------
# 2. cns_privacy: diagnostics + fail-closed behavior
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw", UNKNOWN_VISIBILITIES)
def test_privacy_normalize_fail_closed_warns_and_clamps(raw: str, caplog: pytest.LogCaptureFixture) -> None:
    with pytest.raises(ValueError):
        cns_privacy.normalize_visibility(raw)
    with caplog.at_level(logging.WARNING, logger=cns_privacy.__name__):
        assert cns_privacy.normalize_visibility_fail_closed(raw, context="unit") == "local_private"
    assert any("clamping fail-closed" in rec.getMessage() for rec in caplog.records)


@pytest.mark.parametrize("raw", ["public", "repo_private", "tracked", "local_private", "private", None, True, False])
def test_privacy_normalize_fail_closed_valid_inputs_silent(raw: Any, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger=cns_privacy.__name__):
        assert cns_privacy.normalize_visibility_fail_closed(raw) == cns_privacy.normalize_visibility(raw)
    assert not caplog.records


def _privacy_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(
        ".cns-local/\n.eos-local/\n.cns-board/\n.eos-board/\n.cns-site/\n.eos-site/\n", encoding="utf-8"
    )
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["privacy"] = {"repo_posture": "private_may_publish"}
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    _git(repo, "add", ".gitignore", "cns")
    _git(repo, "commit", "-m", "Initial setup")
    pub_ep = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_ep, "EPIC_001_PUB", "Public", light=True)
    return repo, pub_ep


def _write_card(epic_dir: Path, card_id: str, *, front: dict[str, Any] | None = None, body: str = "Note.\n") -> Path:
    fm: dict[str, Any] = {
        "id": card_id,
        "title": f"Card {card_id}",
        "stage": card_id.split("-")[0],
        "status": "todo",
    }
    fm.update(front or {})
    work = epic_dir / "_cns" / "work"
    work.mkdir(parents=True, exist_ok=True)
    path = work / f"{card_id}.md"
    path.write_text(f"---\n{yaml.safe_dump(fm, sort_keys=False)}---\n\n{body}", encoding="utf-8")
    return path


def _unknown_vis_findings(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [f for f in report["findings"] if (f.get("details") or {}).get("decision") == "unknown_visibility"]


def test_check_privacy_unknown_card_visibility_error_strict_warning_non_strict(tmp_path: Path) -> None:
    repo, pub_ep = _privacy_repo(tmp_path)
    _write_card(pub_ep, "S1-01", front={"visibility": "bogus_tier"})

    strict_report = cns_privacy.check_privacy(repo, strict=True)
    strict_hits = _unknown_vis_findings(strict_report)
    assert len(strict_hits) == 1
    assert strict_hits[0]["severity"] == "error"
    assert strict_hits[0]["code"] == "PRIV-00"
    assert "bogus_tier" in strict_hits[0]["reason"]
    assert strict_report["ok"] is False

    lax_hits = _unknown_vis_findings(cns_privacy.check_privacy(repo, strict=False))
    assert [h["severity"] for h in lax_hits] == ["warning"]


def test_check_privacy_unknown_card_visibility_is_classified_private_not_public(tmp_path: Path) -> None:
    repo, _pub_ep = _privacy_repo(tmp_path)
    reasons = cns_privacy._explain_private_policy_match(visibility="bogus_tier", repo_root=repo)
    assert any("unrecognized" in r and "local_private" in r for r in reasons)
    for valid in ("public", "tracked", None, ""):
        assert cns_privacy._explain_private_policy_match(visibility=valid, repo_root=repo) == []


def test_check_privacy_unknown_stream_visibility_surfaces_and_clamps_private(tmp_path: Path) -> None:
    repo, _pub_ep = _privacy_repo(tmp_path)
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg["streams"] = [
        {"id": "weird", "kind": "epic_stream", "path": "specs/EPIC_001_PUB", "visibility": "bogus_tier"},
    ]
    cfg_p.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    report = cns_privacy.check_privacy(repo, strict=True)
    hits = _unknown_vis_findings(report)
    assert [h["details"].get("stream_id") for h in hits] == ["weird"]
    assert hits[0]["severity"] == "error"
    assert report["private_streams_checked"] >= 1


def test_check_privacy_valid_visibilities_emit_no_unknown_finding(tmp_path: Path) -> None:
    repo, pub_ep = _privacy_repo(tmp_path)
    _write_card(pub_ep, "S1-01", front={"visibility": "public"})
    _write_card(pub_ep, "S1-02", front={"visibility": "tracked"})
    assert _unknown_vis_findings(cns_privacy.check_privacy(repo, strict=True)) == []


def test_priv06_exemption_not_granted_to_unknown_visibility_source_card(tmp_path: Path) -> None:
    repo, pub_ep = _privacy_repo(tmp_path)
    priv_ep = repo / ".cns-local" / "streams" / "crm" / "EPIC_099_CRM"
    epic_mod.init_epic(priv_ep, "EPIC_099_CRM", "Private CRM", light=True)
    _write_streams(repo, [_crm_stream()])
    _write_card(priv_ep, "CRM-02", front={"visibility": "local_private"})

    bogus_src = _write_card(pub_ep, "S1-02", front={"visibility": "bogus_tier", "related": ["CRM-02"]})
    assert cns_privacy.check_priv06_references(repo, card_path=bogus_src)
    private_src = _write_card(pub_ep, "S1-03", front={"visibility": "local_private", "related": ["CRM-02"]})
    assert cns_privacy.check_priv06_references(repo, card_path=private_src) == []


# ---------------------------------------------------------------------------
# 3. PRIV-06 triage_inbox boundary
# ---------------------------------------------------------------------------

INBOX_EPIC = "EPIC_098_INB"
CRM_EPIC = "EPIC_099_CRM"


def _crm_stream() -> dict[str, Any]:
    return {
        "id": "crm",
        "title": "CRM",
        "kind": "epic_stream",
        "path": f".cns-local/streams/crm/{CRM_EPIC}",
        "private": True,
    }


def _inbox_stream() -> dict[str, Any]:
    return {
        "id": "inbox",
        "title": "Inbox",
        "kind": "triage_inbox",
        "path": f".cns-local/streams/inbox/{INBOX_EPIC}",
        "private": True,
    }


def _write_streams(repo: Path, entries: list[dict[str, Any]]) -> None:
    local_cfg = repo / ".cns-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(yaml.safe_dump({"streams": entries}, sort_keys=False), encoding="utf-8")


def _inbox_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo, pub_ep = _privacy_repo(tmp_path)
    inbox_ep = repo / ".cns-local" / "streams" / "inbox" / INBOX_EPIC
    crm_ep = repo / ".cns-local" / "streams" / "crm" / CRM_EPIC
    epic_mod.init_epic(inbox_ep, INBOX_EPIC, "Inbox", light=True)
    epic_mod.init_epic(crm_ep, CRM_EPIC, "Private CRM", light=True)
    _write_streams(repo, [_inbox_stream(), _crm_stream()])
    _write_card(inbox_ep, "INB-20261215-003", front={"visibility": "local_private"})
    _write_card(inbox_ep, "NOT-09", front={"visibility": "local_private"})
    _write_card(crm_ep, "CRM-02", front={"visibility": "local_private"})
    _write_card(crm_ep, "NOT-07", front={"visibility": "local_private"})
    return repo, pub_ep


def _p6(repo: Path, card: Path) -> list[dict[str, Any]]:
    return cns_privacy.check_priv06_references(repo, card_path=card)


def test_priv06_promoted_from_inbox_backlink_passes(tmp_path: Path) -> None:
    repo, pub_ep = _inbox_repo(tmp_path)
    card = _write_card(
        pub_ep,
        "S1-02",
        front={"promoted_from": "INB-20261215-003"},
        body="Promoted from INB-20261215-003 via Ship-to-Notify.\n",
    )
    assert _p6(repo, card) == []


def test_priv06_inbox_non_inb_private_card_and_confidential_streams_still_fail(tmp_path: Path) -> None:
    repo, pub_ep = _inbox_repo(tmp_path)
    for idx, ref in enumerate(("NOT-09", "CRM-02", "NOT-07"), start=2):
        card = _write_card(pub_ep, f"S1-0{idx}", front={"promoted_from": ref})
        hits = _p6(repo, card)
        assert hits, f"{ref} must still fail PRIV-06"
        assert all(h["code"] == "PRIV-06" for h in hits)


def test_priv06_inbox_paths_and_epic_qualified_refs_still_fail(tmp_path: Path) -> None:
    repo, pub_ep = _inbox_repo(tmp_path)
    for idx, ref in enumerate(
        (
            ".cns-local/private/inbox/INB-20261215-003.md",
            f".cns-local/streams/inbox/{INBOX_EPIC}/_cns/work/INB-20261215-003.md",
            f"{INBOX_EPIC}/INB-20261215-003",
        ),
        start=2,
    ):
        card = _write_card(pub_ep, f"S1-0{idx}", front={"promoted_from": ref})
        assert _p6(repo, card), f"{ref} must still fail PRIV-06"


def test_priv06_inbox_exemption_keyed_on_stream_kind_not_arbitrary_private_stream(tmp_path: Path) -> None:
    repo, pub_ep = _privacy_repo(tmp_path)
    priv_ep = repo / ".cns-local" / "streams" / "misc" / "EPIC_097_MSC"
    epic_mod.init_epic(priv_ep, "EPIC_097_MSC", "Misc", light=True)
    _write_streams(
        repo,
        [
            {
                "id": "misc",
                "kind": "epic_stream",
                "path": ".cns-local/streams/misc/EPIC_097_MSC",
                "private": True,
            }
        ],
    )
    _write_card(priv_ep, "INB-20261215-003", front={"visibility": "local_private"})
    card = _write_card(pub_ep, "S1-02", front={"promoted_from": "INB-20261215-003"})
    assert _p6(repo, card)


def test_check_privacy_strict_passes_with_inbox_backlink(tmp_path: Path) -> None:
    repo, pub_ep = _inbox_repo(tmp_path)
    _write_card(pub_ep, "S1-02", front={"promoted_from": "INB-20261215-003"})
    report = cns_privacy.check_privacy(repo, strict=True)
    assert [f for f in report["findings"] if f["code"] == "PRIV-06"] == []


# ---------------------------------------------------------------------------
# 4. PATH-safe ssh-keygen resolution
# ---------------------------------------------------------------------------


def _make_exe(path: Path, mode: int = 0o755) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path.chmod(mode)
    return path


@pytest.fixture
def trusted_sys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A synthetic 'system' root with a trusted bin dir; the module allowlists are redirected to it."""
    sys_root = (tmp_path / "sysroot").resolve()
    bin_dir = sys_root / "bin"
    bin_dir.mkdir(parents=True)
    bin_dir.chmod(0o755)
    sys_root.chmod(0o755)
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_DIRS", (str(bin_dir),))
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_ROOTS", (str(sys_root),))
    return sys_root


def test_resolve_ssh_keygen_accepts_trusted_system_executable(trusted_sys: Path) -> None:
    exe = _make_exe(trusted_sys / "bin" / "ssh-keygen")
    got = cns_trust._resolve_trusted_ssh_keygen(repo_root=trusted_sys.parent / "elsewhere")
    assert got == str(exe)
    assert os.path.isabs(got)


def test_resolve_ssh_keygen_real_system_binary_is_absolute_when_present() -> None:
    if not any(Path(d, "ssh-keygen").exists() for d in cns_trust._TRUSTED_SSH_KEYGEN_DIRS):
        pytest.skip("no system ssh-keygen on this host")
    try:
        got = cns_trust._resolve_trusted_ssh_keygen()
    except cns_trust.UntrustedExecutableError:
        pytest.skip("host ssh-keygen lives in a directory this policy rejects")
    assert os.path.isabs(got)
    assert got != "ssh-keygen"


def test_resolve_ssh_keygen_rejects_repo_local_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = (tmp_path / "repo").resolve()
    local_bin = repo / "tools" / "bin"
    _make_exe(local_bin / "ssh-keygen")
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_DIRS", (str(local_bin),))
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_ROOTS", (str(tmp_path.resolve()),))
    with pytest.raises(cns_trust.UntrustedExecutableError, match="inside repository"):
        cns_trust._resolve_trusted_ssh_keygen(repo_root=repo)


def test_resolve_ssh_keygen_ignores_relative_and_ambient_path(
    tmp_path: Path, trusted_sys: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trusted = _make_exe(trusted_sys / "bin" / "ssh-keygen")
    cwd = tmp_path / "cwd"
    fake = _make_exe(cwd / "ssh-keygen")
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("PATH", f".{os.pathsep}bin{os.pathsep}{cwd}")
    got = cns_trust._resolve_trusted_ssh_keygen()
    assert got == str(trusted)
    assert got != str(fake)


def test_resolve_ssh_keygen_never_falls_back_to_ambient_path(
    tmp_path: Path, trusted_sys: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Nothing in the trusted dir; a fake sits on the ambient (relative and absolute) PATH.
    cwd = tmp_path / "cwd"
    _make_exe(cwd / "ssh-keygen")
    abs_path_dir = tmp_path / "ambient"
    _make_exe(abs_path_dir / "ssh-keygen")
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("PATH", f".{os.pathsep}{abs_path_dir}")
    with pytest.raises(cns_trust.UntrustedExecutableError, match="refusing to use ambient PATH"):
        cns_trust._resolve_trusted_ssh_keygen()


def test_resolve_ssh_keygen_rejects_relative_allowlist_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cwd = tmp_path / "cwd"
    _make_exe(cwd / "rel" / "bin" / "ssh-keygen")
    monkeypatch.chdir(cwd)
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_DIRS", ("rel/bin",))
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_ROOTS", (str(tmp_path.resolve()),))
    with pytest.raises(cns_trust.UntrustedExecutableError, match="relative"):
        cns_trust._resolve_trusted_ssh_keygen()


@pytest.mark.parametrize("dir_mode", [0o777, 0o1777])
def test_resolve_ssh_keygen_rejects_world_writable_directory(trusted_sys: Path, dir_mode: int) -> None:
    _make_exe(trusted_sys / "bin" / "ssh-keygen")
    (trusted_sys / "bin").chmod(dir_mode)
    with pytest.raises(cns_trust.UntrustedExecutableError, match="world-writable"):
        cns_trust._resolve_trusted_ssh_keygen()


def test_resolve_ssh_keygen_rejects_world_writable_file(trusted_sys: Path) -> None:
    _make_exe(trusted_sys / "bin" / "ssh-keygen", mode=0o777)
    with pytest.raises(cns_trust.UntrustedExecutableError, match="world-writable file"):
        cns_trust._resolve_trusted_ssh_keygen()


def test_resolve_ssh_keygen_rejects_non_executable(trusted_sys: Path) -> None:
    _make_exe(trusted_sys / "bin" / "ssh-keygen", mode=0o644)
    with pytest.raises(cns_trust.UntrustedExecutableError, match="not an executable"):
        cns_trust._resolve_trusted_ssh_keygen()


def test_resolve_ssh_keygen_rejects_symlink_escaping_trusted_roots(tmp_path: Path, trusted_sys: Path) -> None:
    outside = _make_exe((tmp_path / "outside").resolve() / "ssh-keygen")
    (trusted_sys / "bin" / "ssh-keygen").symlink_to(outside)
    with pytest.raises(cns_trust.UntrustedExecutableError, match="outside trusted system roots"):
        cns_trust._resolve_trusted_ssh_keygen()


def test_resolve_ssh_keygen_rejects_symlink_into_world_writable_directory(trusted_sys: Path) -> None:
    ww = trusted_sys / "shared"
    _make_exe(ww / "ssh-keygen")
    ww.chmod(0o777)
    (trusted_sys / "bin" / "ssh-keygen").symlink_to(ww / "ssh-keygen")
    with pytest.raises(cns_trust.UntrustedExecutableError, match="world-writable"):
        cns_trust._resolve_trusted_ssh_keygen()


def test_resolve_ssh_keygen_rejects_symlink_into_repo(tmp_path: Path, trusted_sys: Path) -> None:
    repo = trusted_sys / "repo"
    target = _make_exe(repo / "vendored" / "ssh-keygen")
    (trusted_sys / "bin" / "ssh-keygen").symlink_to(target)
    with pytest.raises(cns_trust.UntrustedExecutableError, match="inside repository"):
        cns_trust._resolve_trusted_ssh_keygen(repo_root=repo)


def test_resolve_ssh_keygen_accepts_symlink_staying_inside_trusted_roots(trusted_sys: Path) -> None:
    real = _make_exe(trusted_sys / "libexec" / "ssh-keygen")
    (trusted_sys / "bin" / "ssh-keygen").symlink_to(real)
    # The validated real target is returned (not the symlink) to close the re-point TOCTOU window.
    assert cns_trust._resolve_trusted_ssh_keygen() == str(real.resolve())


def test_nixos_and_linuxbrew_ssh_keygen_locations_are_allowlisted() -> None:
    for d in ("/run/current-system/sw/bin", "/nix/var/nix/profiles/default/bin", "/home/linuxbrew/.linuxbrew/bin"):
        assert d in cns_trust._TRUSTED_SSH_KEYGEN_DIRS
    for r in ("/nix/store", "/nix/var/nix/profiles", "/run/current-system", "/home/linuxbrew/.linuxbrew"):
        assert r in cns_trust._TRUSTED_SSH_KEYGEN_ROOTS
    # Every entry stays absolute; the user's own ~/.linuxbrew is never trusted.
    assert all(os.path.isabs(p) for p in (*cns_trust._TRUSTED_SSH_KEYGEN_DIRS, *cns_trust._TRUSTED_SSH_KEYGEN_ROOTS))
    assert not any(".linuxbrew" in p and not p.startswith("/home/linuxbrew/") for p in cns_trust._TRUSTED_SSH_KEYGEN_DIRS)


@pytest.fixture
def chrooted_allowlist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Re-root the real NixOS/Linuxbrew allowlist entries under a synthetic filesystem root."""
    fs = (tmp_path / "fs").resolve()
    fs.mkdir()
    fs.chmod(0o755)
    monkeypatch.setattr(
        cns_trust, "_TRUSTED_SSH_KEYGEN_DIRS", tuple(f"{fs}{d}" for d in cns_trust._TRUSTED_SSH_KEYGEN_DIRS)
    )
    monkeypatch.setattr(
        cns_trust, "_TRUSTED_SSH_KEYGEN_ROOTS", tuple(f"{fs}{r}" for r in cns_trust._TRUSTED_SSH_KEYGEN_ROOTS)
    )
    return fs


def _nix_layout(fs: Path) -> Path:
    real = _make_exe(fs / "nix" / "store" / "abc123-openssh-9.9" / "bin" / "ssh-keygen")
    for d in (fs / "nix", fs / "nix" / "store", real.parent.parent, real.parent):
        d.chmod(0o755)
    profile_bin = fs / "run" / "current-system" / "sw" / "bin"
    profile_bin.mkdir(parents=True)
    (profile_bin / "ssh-keygen").symlink_to(real)
    return real


def test_resolve_ssh_keygen_accepts_nixos_profile_symlink_into_store(chrooted_allowlist: Path) -> None:
    real = _nix_layout(chrooted_allowlist)
    assert cns_trust._resolve_trusted_ssh_keygen() == str(real.resolve())


def test_resolve_ssh_keygen_accepts_linuxbrew_prefix(chrooted_allowlist: Path) -> None:
    real = _make_exe(chrooted_allowlist / "home" / "linuxbrew" / ".linuxbrew" / "Cellar" / "openssh" / "bin" / "ssh-keygen")
    brew_bin = chrooted_allowlist / "home" / "linuxbrew" / ".linuxbrew" / "bin"
    brew_bin.mkdir(parents=True)
    (brew_bin / "ssh-keygen").symlink_to(real)
    assert cns_trust._resolve_trusted_ssh_keygen() == str(real.resolve())


def test_resolve_ssh_keygen_nixos_world_writable_store_dir_rejected(chrooted_allowlist: Path) -> None:
    real = _nix_layout(chrooted_allowlist)
    real.parent.chmod(0o777)
    with pytest.raises(cns_trust.UntrustedExecutableError, match="world-writable"):
        cns_trust._resolve_trusted_ssh_keygen()


def test_resolve_ssh_keygen_nixos_profile_inside_repo_rejected(chrooted_allowlist: Path) -> None:
    _nix_layout(chrooted_allowlist)
    with pytest.raises(cns_trust.UntrustedExecutableError, match="inside repository"):
        cns_trust._resolve_trusted_ssh_keygen(repo_root=chrooted_allowlist / "nix")


def _signed_manifest_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "signed_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    install_mod.install(repo)
    (repo / "cns" / cns_trust.MANIFEST_SIG_FILENAME).write_text("placeholder signature\n", encoding="utf-8")
    (repo / "cns" / cns_trust.OFFICIAL_SIGNERS_FILENAME).write_text("placeholder signers\n", encoding="utf-8")
    return repo


def test_manifest_signature_verification_uses_resolved_absolute_executable(
    tmp_path: Path, trusted_sys: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trusted = _make_exe(trusted_sys / "bin" / "ssh-keygen")
    repo = _signed_manifest_repo(tmp_path)
    # Decoys on a relative PATH and inside the repository must never be executed.
    _make_exe(repo / "ssh-keygen")
    _make_exe(repo / "cns" / "ssh-keygen")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", f".{os.pathsep}{repo}")

    calls: list[list[str]] = []

    def _fake_run(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(cns_trust.subprocess, "run", _fake_run)
    report = cns_trust.verify_repo_security(repo, include_global=False)
    assert len(calls) == 1
    assert calls[0][0] == str(trusted)
    assert not any("signature" in f.lower() for f in report["critical_findings"])


def test_manifest_signature_verification_fails_closed_without_trusted_ssh_keygen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _signed_manifest_repo(tmp_path)
    _make_exe(repo / "ssh-keygen")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", f".{os.pathsep}{repo}")
    monkeypatch.setattr(cns_trust, "_TRUSTED_SSH_KEYGEN_DIRS", ())

    def _boom(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("ssh-keygen must not be executed without a trusted binary")

    monkeypatch.setattr(cns_trust.subprocess, "run", _boom)
    report = cns_trust.verify_repo_security(repo, include_global=False)
    assert report["ok"] is False
    assert any("cannot be verified" in f and "ssh-keygen" in f for f in report["critical_findings"])


def test_manifest_signature_verification_rejects_bad_signature_result(
    tmp_path: Path, trusted_sys: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _make_exe(trusted_sys / "bin" / "ssh-keygen")
    repo = _signed_manifest_repo(tmp_path)
    monkeypatch.setattr(
        cns_trust.subprocess,
        "run",
        lambda cmd, **_k: subprocess.CompletedProcess(cmd, 255, b"", b"bad"),
    )
    report = cns_trust.verify_repo_security(repo, include_global=False)
    assert report["ok"] is False
    assert any("failed SSH cryptographic signature verification" in f for f in report["critical_findings"])


# ---------------------------------------------------------------------------
# 5. Hardcoded CNS_VERSION fallback AST ratchet
# ---------------------------------------------------------------------------


def _scan_fake_framework(tmp_path: Path, files: dict[str, str]) -> list[str]:
    fw = tmp_path / "ratchet_repo" / "framework"
    fw.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (fw / name).write_text(text, encoding="utf-8")
    errors: list[str] = []
    invariants.check_no_hardcoded_cns_version_fallbacks(errors, repo_root=tmp_path / "ratchet_repo")
    return errors


@pytest.mark.parametrize(
    "snippet",
    [
        'try:\n    from cns_version import CNS_VERSION\nexcept ImportError:\n    CNS_VERSION = "2.5.0"\n',
        '_CNS_VERSION = "1.9.4"\n',
        'EOS_VERSION = "1.0.0-rc1"\n',
        'CNS_VERSION: str = "3.0.0"\n',
        'CNS_VERSION = os.environ.get("V") or "2.5.0"\n',
        'v = getattr(mod, "CNS_VERSION", "2.5.0")\n',
    ],
)
def test_version_ratchet_rejects_hardcoded_semver_fallback(tmp_path: Path, snippet: str) -> None:
    errors = _scan_fake_framework(tmp_path, {"cns_sample.py": "import os\n" + snippet})
    assert len(errors) == 1
    assert "cns_sample.py" in errors[0]
    assert "Hardcoded version fallback violation" in errors[0]


def test_version_ratchet_allows_unknown_sentinel_aliases_and_unrelated_constants(tmp_path: Path) -> None:
    errors = _scan_fake_framework(
        tmp_path,
        {
            "cns_ok.py": (
                "try:\n    from cns_version import CNS_VERSION\n"
                'except ImportError:\n    CNS_VERSION = "0.0.0-unknown"\n'
                "EOS_VERSION = CNS_VERSION\n"
                'SCHEMA_VERSION = "1.0.0"\n'
                'UA = f"SwarmCNS/{CNS_VERSION}"\n'
            ),
        },
    )
    assert errors == []


def test_version_ratchet_exempts_cns_version_module_only(tmp_path: Path) -> None:
    errors = _scan_fake_framework(
        tmp_path,
        {"cns_version.py": 'CNS_VERSION = "2.5.1"\nEOS_VERSION = CNS_VERSION\n'},
    )
    assert errors == []
    errors = _scan_fake_framework(tmp_path, {"cns_other.py": 'CNS_VERSION = "2.5.1"\n'})
    assert len(errors) == 1


def test_version_ratchet_live_framework_has_no_hardcoded_fallbacks() -> None:
    errors: list[str] = []
    invariants.check_no_hardcoded_cns_version_fallbacks(errors)
    assert errors == []


@pytest.mark.parametrize("module", ["cns_llm_router", "cns_upstream", "cns_webhooks"])
def test_import_failure_fallback_uses_unknown_sentinel(module: str) -> None:
    text = (FRAMEWORK / f"{module}.py").read_text(encoding="utf-8")
    assert 'CNS_VERSION = "0.0.0-unknown"' in text
