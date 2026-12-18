"""Comprehensive tests for EOS v1.9.4 Custom Card-ID Prefixes, Stream Settings, L0 Lockdown & Bare-Regex Sweep (S1-01)."""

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
import cns_control  # noqa: E402
import cns_guard  # noqa: E402
import cns_mandates  # noqa: E402
import cns_mcp  # noqa: E402
import cns_privacy  # noqa: E402
import cns_replay  # noqa: E402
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
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_config.clear_module_hook_cache()
    streams.clear_caches()
    return fake_home


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _init_repo(tmp_path: Path, name: str = "repo", *, posture: str = "private_may_publish") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")
    install_mod.install(repo, with_starter=False)
    (repo / ".gitignore").write_text(
        ".eos-local/\n.eos-board/\n.eos-site/\n.eos-chat/\neos/cns_local_streams.yaml\n",
        encoding="utf-8",
    )
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["privacy"] = {"repo_posture": posture}
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")
    _git(repo, "add", ".gitignore", "cns")
    _git(repo, "commit", "-m", "Initial EOS setup")
    return repo


def _call_mcp(srv: cns_mcp.EosMcpServer, tool: str, args: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    resp = srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        }
    )
    assert resp is not None and "result" in resp
    res = resp["result"]
    payload = json.loads(res["content"][0]["text"])
    return bool(res.get("isError", False)), payload


# ---------------------------------------------------------------------------
# 1. Custom Card-ID Prefix Validation, Declarative Sources & Path-Safety
# ---------------------------------------------------------------------------


def test_validate_custom_card_id_prefix_positive_and_negative() -> None:
    for valid in ("LEG", "OPS", "A1", "SEC2026", "ABCDEFGH", "FIN"):
        assert cns_config.validate_custom_card_id_prefix(valid) == valid

    for invalid in (
        "",
        "   ",
        "A",
        "D",
        "X",
        "Z",
        "OI",
        "EPIC",
        "MSG",
        "DEC",
        "S1",
        "S2",
        "S99",
        "S100",
        "leg",
        "Leg",
        "1ABC",
        "A-B",
        "A_B",
        "ABCDEFGHI",  # 9 chars (>8)
        None,
        123,
    ):
        with pytest.raises(ValueError):
            cns_config.validate_custom_card_id_prefix(invalid)


def test_prefix_partitioning_and_safe_existing_card_id(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "pfx_repo")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["card_id_prefixes"] = ["DOC"]
    cfg_data["streams"] = [
        {
            "id": "legal",
            "title": "Legal",
            "kind": "epic_stream",
            "path": "specs/STREAMS/legal/EPIC_001_LEG",
            "card_id_prefix": "LEG",
            "private": False,
        }
    ]
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    # Tracked public epic with EPIC.md front matter prefix
    pub_ep = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_ep, "EPIC_001_PUB", "Public Epic", light=True)
    ep_md = pub_ep / "_cns" / "EPIC.md"
    ep_md.write_text(
        ep_md.read_text(encoding="utf-8").replace("\n---\n", "\ncard_id_prefix: PUBX\n---\n", 1),
        encoding="utf-8",
    )

    # Private local stream with exclusive prefix SEC
    priv_ep = repo / ".eos-local" / "streams" / "sec" / "EPIC_002_SEC"
    epic_mod.init_epic(priv_ep, "EPIC_002_SEC", "Security Private", light=True)
    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "sec",
                        "title": "Security",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/sec/EPIC_002_SEC",
                        "card_id_prefix": "SEC",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    # Public view (include_local=False) MUST exclude SEC, even if epic_root is private!
    pub_stages = cns_config.all_stages(repo_root=repo, include_local=False, epic_root=pub_ep)
    assert "DOC" in pub_stages
    assert "LEG" in pub_stages
    assert "PUBX" in pub_stages
    assert "SEC" not in pub_stages

    pub_stages_with_priv_ep = cns_config.all_stages(repo_root=repo, include_local=False, epic_root=priv_ep)
    assert "SEC" not in pub_stages_with_priv_ep

    # Local view (include_local=True) includes SEC
    all_stg = cns_config.all_stages(repo_root=repo, include_local=True)
    assert "SEC" in all_stg
    assert "LEG" in all_stg
    assert cns_config.private_exclusive_prefixes(repo_root=repo) == frozenset({"SEC"})

    pub_re = cns_config.card_id_re(repo_root=repo, include_local=False, epic_root=pub_ep)
    assert pub_re.match("LEG-01")
    assert pub_re.match("PUBX-01")
    assert not pub_re.match("SEC-01")

    priv_re = cns_config.card_id_re(repo_root=repo, include_local=True)
    assert priv_re.match("SEC-01")

    # is_safe_existing_card_id allows existing custom-prefix card on disk, rejects traversal/symlinks/D-*
    custom_card = pub_ep / "_cns" / "work" / "CUSTOM-01.md"
    custom_card.write_text("---\nid: CUSTOM-01\ntitle: Custom\nstage: CUSTOM\nstatus: todo\n---\n", encoding="utf-8")
    assert cns_config.is_safe_existing_card_id("CUSTOM-01", work_dir=pub_ep / "_cns" / "work") is True
    assert cns_config.is_safe_existing_card_id("MISSING-01", work_dir=pub_ep / "_cns" / "work", require_on_disk=True) is False
    assert cns_config.is_safe_existing_card_id("D-20261210-01", work_dir=pub_ep / "_cns" / "work", require_on_disk=False) is False
    for bad_id in ("../S1-01", "a/b", "a\\b", "S1-01\x00", "..", ""):
        assert cns_config.is_safe_existing_card_id(bad_id, work_dir=pub_ep / "_cns" / "work", require_on_disk=False) is False

    outside = tmp_path / "outside.md"
    outside.write_text("secret", encoding="utf-8")
    sym_card = pub_ep / "_cns" / "work" / "SYM-01.md"
    sym_card.symlink_to(outside)
    assert cns_config.is_safe_existing_card_id("SYM-01", work_dir=pub_ep / "_cns" / "work") is False


# ---------------------------------------------------------------------------
# 2. 4-Layer Dynamic stream_settings, Save Routing, Pin Compatibility & PRIV-06
# ---------------------------------------------------------------------------


def test_4_layer_stream_settings_and_save_routing(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "ss_repo")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["streams"] = [
        {
            "id": "epics",
            "title": "Epics",
            "kind": "epics_dir",
            "path": "specs",
            "private": False,
        },
        {
            "id": "ideas",
            "title": "Ideas",
            "kind": "epic_stream",
            "category": "ideas",
            "path": "specs/STREAMS/ideas",
            "settings": {"human_fast_trash": True},
            "private": False,
        },
        {
            "id": "legal",
            "title": "Legal",
            "kind": "epic_stream",
            "path": "specs/STREAMS/legal",
            "settings": {"card_id_prefix": "LEG", "skeptic_policy": "require"},
            "private": False,
        },
    ]
    cfg_data["stream_settings"] = {
        "_defaults": {"human_fast_trash": False},
        "by_kind": {
            "standing_stream": {"skeptic_policy": "skip_non_code"},
            "delivery_epic": {"skeptic_policy": "inherit"},
        },
        "legal": {"skeptic_policy": "skip_non_code"},  # layer 4 overrides layer 3 inline
    }
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "founder_crm",
                        "title": "Founder CRM",
                        "kind": "epic_stream",
                        "category": "crm",
                        "path": ".eos-local/streams/founder_crm",
                        "private": True,
                    }
                ],
                "stream_settings": {
                    "founder_crm": {"card_id_prefix": "FCRM", "human_fast_trash": True},
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    all_ss = cns_config.load_all_stream_settings(repo_root=repo)
    assert all_ss["epics"]["skeptic_policy"] == "inherit"
    assert all_ss["ideas"]["skeptic_policy"] == "skip_non_code"
    assert all_ss["ideas"]["human_fast_trash"] is True
    assert all_ss["legal"]["card_id_prefix"] == "LEG"
    assert all_ss["legal"]["skeptic_policy"] == "skip_non_code"
    assert all_ss["founder_crm"]["card_id_prefix"] == "FCRM"
    assert all_ss["founder_crm"]["skeptic_policy"] == "skip_non_code"
    assert all_ss["founder_crm"]["source_scope"] == "local_private"
    assert all_ss["inbox"]["skeptic_policy"] == "skip_non_code"
    assert all_ss["inbox"]["auto_dispatch"] is False

    # Saving Inbox auto_dispatch=True MUST fail closed
    with pytest.raises(ValueError, match="auto_dispatch"):
        cns_config.save_stream_settings(repo, "inbox", {"auto_dispatch": True})

    # Saving private stream routes exclusively to .eos-local/cns_local_streams.yaml
    saved_priv = cns_config.save_stream_settings(repo, "founder_crm", {"card_id_prefix": "VIP", "skeptic_policy": "skip"})
    assert saved_priv["card_id_prefix"] == "VIP"
    assert saved_priv["skeptic_policy"] == "skip"
    tracked_after = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8"))
    assert "founder_crm" not in (tracked_after.get("stream_settings") or {})
    local_after = cns_config.yaml_safe_load(local_cfg.read_text(encoding="utf-8"))
    assert local_after["stream_settings"]["founder_crm"]["card_id_prefix"] == "VIP"

    # Leaking private stream ID into tracked stream_settings is flagged by DOC-11 helper
    tracked_after["stream_settings"]["founder_crm"] = {"skeptic_policy": "skip"}
    cfg_p.write_text(yaml.safe_dump(tracked_after, sort_keys=False), encoding="utf-8")
    leaks = cns_config.find_tracked_private_stream_settings_leaks(repo)
    assert any(f["category"] == "private_stream_settings_in_tracked_config" for f in leaks)


def test_privacy_pin_backward_compat_and_stream_settings_tamper_and_priv06(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Raw private IDs are asserted below: pin local (non-CI) mode so CI=true redaction does not apply.
    monkeypatch.delenv("CI", raising=False)
    repo = _init_repo(tmp_path, "pin_repo", posture="public")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"

    # Backward compatibility: without stream_settings, sha256 matches legacy computation
    sha_before = cns_privacy.compute_privacy_policy_sha256(repo)
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human", update_config=False)
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # Adding non-privacy tracked stream_settings leaves canonical privacy sha256 intact (v2.2.4 INB-20261214-003)
    cns_config.save_stream_settings(repo, "epics", {"skeptic_policy": "skip"})
    sha_after = cns_privacy.compute_privacy_policy_sha256(repo)
    assert sha_after == sha_before
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # Mutating privacy: config DOES change sha256 -> pin detects tampering!
    cfg_tamper = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_tamper["privacy"]["repo_posture"] = "local_only"
    cfg_p.write_text(yaml.safe_dump(cfg_tamper, sort_keys=False), encoding="utf-8")
    pin_check = cns_privacy.verify_repo_privacy_pin(repo)
    assert pin_check["valid"] is False
    assert pin_check["reason"] == "deny_policy_pin_tampered"

    # Re-pinning back to public updates pin cleanly
    cns_privacy.pin_repo_privacy_posture(repo, "public", by="human", update_config=True)
    assert cns_privacy.verify_repo_privacy_pin(repo)["valid"] is True

    # PRIV-06 detects public card referencing private-stream-exclusive <PREFIX>-\d+
    priv_ep = repo / ".eos-local" / "streams" / "vault" / "EPIC_010_VLT"
    epic_mod.init_epic(priv_ep, "EPIC_010_VLT", "Vault", light=True)
    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "vault",
                        "title": "Vault",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/vault/EPIC_010_VLT",
                        "card_id_prefix": "VLT",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    pub_ep = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_ep, "EPIC_001_PUB", "Public", light=True)
    leaky_card = epic_mod.new_card(
        epic_mod.load_epic(pub_ep),
        "S1-01",
        "Leaky Reference",
        "S1",
        scope="Follow up on VLT-42 confidential item.",
    )
    hits = cns_privacy.check_priv06_references(repo, card_path=leaky_card)
    assert hits and hits[0]["code"] == "PRIV-06"
    assert "VLT-42" in hits[0]["reason"]

    # Valid Private -> Public public_ref passes PRIV-06 (written directly since S1-02 updates epic.py new_card)
    priv_card = priv_ep / "_cns" / "work" / "VLT-42.md"
    priv_card.write_text(
        "---\nid: VLT-42\ntitle: Private Item\nstage: VLT\nstatus: todo\nvisibility: private\n"
        "public_ref: EPIC_001_PUB/S1-01\n---\n\n## Scope\nPrivate note.\n",
        encoding="utf-8",
    )
    assert cns_privacy.check_priv06_references(repo, card_path=priv_card) == []


# ---------------------------------------------------------------------------
# 3. L0 Local-Streams Lockdown & Anti-Shadowing in load_streams_config
# ---------------------------------------------------------------------------


def test_l0_local_streams_lockdown_and_anti_shadowing(tmp_path: Path) -> None:
    for p in ("eos/cns_local_streams.yaml", "cns_local_streams.yaml", "**/cns_local_streams.yaml"):
        assert p in cns_mandates.CONSTITUTIONAL_IMMUTABLE_PATHS
        assert p in cns_mandates.UNIVERSAL_CONSTITUTIONAL_IMMUTABLE_PATHS
        assert p in cns_mandates.TIER_LOCKED_PATHS["L0"]
    assert "cns_local_streams.yaml" in cns_guard._PROTECTED_IMMUTABLE_FRAGMENTS

    repo = _init_repo(tmp_path, "l0_repo")
    for protected_rel in ("eos/cns_local_streams.yaml", ".eos-local/cns_local_streams.yaml"):
        verdict = cns_guard.check_command_safety(repo, f"rm -f {protected_rel}")
        assert verdict["decision"] == "block_protected_immutable"
        assert cns_mandates.is_constitutional_immutable_path(protected_rel, repo_root=repo) is True
        assert cns_mandates.classify_artifact_path(protected_rel, repo_root=repo) == "L0"
        pol = cns_mandates.evaluate_policy(repo, {"action": "edit_file", "path": protected_rel, "mutating": True})
        assert pol["constitutional_wall"] is True
        assert pol["allowed"] is False
        assert pol["blocked"] is True

    # Anti-shadowing: local stream shadowing 'epics' or shared stream ID fails closed
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["streams"] = [
        {"id": "epics", "kind": "epics_dir", "path": "specs/delivery", "private": False},
        {"id": "shared_ops", "kind": "epic_stream", "path": "specs/ops", "private": False},
    ]
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)

    # 1. Shadowing 'epics'
    local_cfg.write_text(
        yaml.safe_dump({"streams": [{"id": "epics", "path": ".eos-local/streams/epics", "private": True}]}),
        encoding="utf-8",
    )
    with pytest.raises(cns_config.SwarmCNSConfigError, match="shadow"):
        cns_config.load_streams_config(repo_root=repo)

    # 2. Shadowing shared stream ID
    local_cfg.write_text(
        yaml.safe_dump({"streams": [{"id": "shared_ops", "path": ".eos-local/streams/ops", "private": True}]}),
        encoding="utf-8",
    )
    with pytest.raises(cns_config.SwarmCNSConfigError, match="shadow"):
        cns_config.load_streams_config(repo_root=repo)

    # 3. Overlapping delivery_epic path
    local_cfg.write_text(
        yaml.safe_dump({"streams": [{"id": "priv_sneak", "path": "specs/delivery/EPIC_001", "private": True}]}),
        encoding="utf-8",
    )
    with pytest.raises(cns_config.SwarmCNSConfigError, match="overlaps"):
        cns_config.load_streams_config(repo_root=repo)


# ---------------------------------------------------------------------------
# 4. Bare-Regex Sweep (streams, cns_replay, cns_mcp, cns_control) & MCP Security
# ---------------------------------------------------------------------------


def test_streams_cache_and_replay_private_prefix_redaction(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "replay_repo")
    sig_before = streams._repo_config_stat_sig(repo_root=repo)

    priv_ep = repo / ".eos-local" / "streams" / "sec" / "EPIC_002_SEC"
    epic_mod.init_epic(priv_ep, "EPIC_002_SEC", "Private Sec", light=True)
    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "sec",
                        "title": "Security",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/sec/EPIC_002_SEC",
                        "card_id_prefix": "SEC",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    sig_after = streams._repo_config_stat_sig(repo_root=repo)
    assert sig_after != sig_before

    # Public epic + private custom-prefix card + commit mentioning SEC-07
    pub_ep = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(pub_ep, "EPIC_001_PUB", "Public Build", light=True)
    epic_mod.new_card(epic_mod.load_epic(pub_ep), "S1-01", "Public Work", "S1", status="done")
    (priv_ep / "_cns" / "work" / "SEC-07.md").write_text(
        "---\nid: SEC-07\ntitle: Confidential Audit\nstage: SEC\nstatus: done\nvisibility: private\n---\n",
        encoding="utf-8",
    )

    (repo / "README.md").write_text("# Public\n", encoding="utf-8")
    _git(repo, "add", "README.md", "specs/EPIC_001_PUB")
    _git(repo, "commit", "-m", "S1-01: ship public feature")
    (repo / "NOTES.txt").write_text("temp", encoding="utf-8")
    _git(repo, "add", "NOTES.txt")
    _git(repo, "commit", "-m", "SEC-07: internal private milestone")

    bundle = cns_replay.compile_replay_bundle(repo)
    subjects = [ev["title_sanitized"] for ev in bundle["events"] if ev["kind"] == "git_commit"]
    assert any("S1-01" in s for s in subjects)
    assert not any("SEC-07" in s for s in subjects)
    assert not any(c["id"] == "SEC-07" for c in bundle["cards"])


def test_mcp_hardening_and_custom_prefix_and_control(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "mcp_repo")
    cfg_p = repo / "cns" / "cns_repo_config.yaml"
    cfg_data = cns_config.yaml_safe_load(cfg_p.read_text(encoding="utf-8")) or {}
    cfg_data["streams"] = [
        {
            "id": "legal",
            "title": "Legal",
            "kind": "epic_stream",
            "path": "specs/STREAMS/legal/EPIC_001_LEG",
            "card_id_prefix": "LEG",
            "private": False,
        }
    ]
    cfg_p.write_text(yaml.safe_dump(cfg_data, sort_keys=False), encoding="utf-8")

    leg_ep = repo / "specs" / "STREAMS" / "legal" / "EPIC_001_LEG"
    epic_mod.init_epic(leg_ep, "EPIC_001_LEG", "Legal Stream", light=True)

    # Also configure private stream with SEC prefix to ensure public error never leaks SEC
    priv_ep = repo / ".eos-local" / "streams" / "sec" / "EPIC_002_SEC"
    epic_mod.init_epic(priv_ep, "EPIC_002_SEC", "Private Sec", light=True)
    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        yaml.safe_dump(
            {
                "streams": [
                    {
                        "id": "sec",
                        "title": "Security",
                        "kind": "epic_stream",
                        "path": ".eos-local/streams/sec/EPIC_002_SEC",
                        "card_id_prefix": "SEC",
                        "private": True,
                    }
                ]
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    # Spoofed human server agent MUST be scrubbed on lifecycle tools & escape walls enforced
    srv = cns_mcp.EosMcpServer(repo, profile="full", agent="Project-Owner")

    for esc_tool in ("cns_override_skeptic", "override_skeptic", "cns_skip_skeptic", "skip-skeptic"):
        is_err, payload = _call_mcp(srv, esc_tool, {})
        assert is_err is True
        assert payload["error_type"] == "HumanOnlyEscapeDenied"

    # cns_new_card accepts public custom prefix LEG without static STAGES failure
    is_err, created = _call_mcp(
        srv,
        "cns_new_card",
        {"epic": "EPIC_001_LEG", "card_id": "LEG-01", "title": "Review Terms", "stage": "LEG"},
    )
    assert is_err is False, created
    assert created["card_id"] == "LEG-01"

    # cns_new_card with INVALID stage still fails InvalidArgumentsError AND never leaks private 'SEC'
    is_err_bad, bad_payload = _call_mcp(
        srv,
        "cns_new_card",
        {"epic": "EPIC_001_LEG", "card_id": "LEG-02", "title": "Bad", "stage": "INVALID"},
    )
    assert is_err_bad is True
    assert bad_payload["error_type"] == "InvalidArgumentsError"
    assert "SEC" not in bad_payload["message"]

    # cns_card_read, cns_search, cns_recall_related, cns_check_pr_proof work for LEG-01
    is_err_rd, rd_payload = _call_mcp(srv, "cns_card_read", {"epic": "EPIC_001_LEG", "card_id": "LEG-01"})
    assert is_err_rd is False, rd_payload
    assert rd_payload["card_id"] == "LEG-01"

    is_err_sr, sr_payload = _call_mcp(srv, "cns_search", {"query": "Review Terms", "scope": "cards"})
    assert is_err_sr is False, sr_payload
    assert any(c.get("id") == "LEG-01" for c in sr_payload.get("cards", []))

    is_err_rc, rc_payload = _call_mcp(srv, "cns_recall_related", {"query": "Review Terms"})
    assert is_err_rc is False, rc_payload

    is_err_pr, pr_payload = _call_mcp(srv, "cns_check_pr_proof", {"epic": "EPIC_001_LEG", "cards": ["LEG-01"]})
    assert is_err_pr is False, pr_payload

    # cns_release rejects override args
    is_err_rel, rel_payload = _call_mcp(
        srv,
        "cns_release",
        {"epic": "EPIC_001_LEG", "card_id": "LEG-01", "override_skeptic": True},
    )
    assert is_err_rel is True
    assert rel_payload["error_type"] == "InvalidArgumentsError"

    # cns_card_trash & cns_card_archive reject allow_broken_refs
    for tname in ("cns_card_trash", "cns_card_archive"):
        is_err_ab, ab_payload = _call_mcp(
            srv,
            tname,
            {"epic": "EPIC_001_LEG", "card_id": "LEG-01", "allow_broken_refs": True},
        )
        assert is_err_ab is True
        assert ab_payload["error_type"] == "InvalidArgumentsError"

    # cns_card_trash scrubs reserved human actor ('Project-Owner' -> 'mcp-agent')
    is_err_tr, tr_payload = _call_mcp(
        srv,
        "cns_card_trash",
        {"epic": "EPIC_001_LEG", "card_id": "LEG-01", "reason": "Cleanup"},
    )
    assert is_err_tr is False, tr_payload
    trashed_card = epic_mod.parse_card(leg_ep / "_cns" / "trash" / "LEG-01.md")
    assert trashed_card.opt("trashed_by") == "mcp-agent"

    # cns_card_restore restores custom-prefix card & scrubs actor
    is_err_rs, rs_payload = _call_mcp(
        srv,
        "cns_card_restore",
        {"epic": "EPIC_001_LEG", "card_id": "LEG-01", "reason": "Reopen"},
    )
    assert is_err_rs is False, rs_payload

    # cns_control.quick_capture_card infers default prefix 'LEG' from stream_settings / stream config
    qc = cns_control.quick_capture_card(repo, "EPIC_001_LEG", "Auto Legal Card", epic_mod=epic_mod)
    assert qc["card_id"] == "LEG-02"

    # cns_control.edit_card accepts custom stage without failing bare em.STAGES check
    ed = cns_control.edit_card(repo, "EPIC_001_LEG", "LEG-02", stage="LEG", epic_mod=epic_mod)
    assert ed["ok"] is True
    assert "stage" in ed["updated_fields"]
    assert epic_mod.parse_card(Path(ed["path"])).stage == "LEG"


def test_local_streams_rejects_dotdot_and_default_specs_overlap(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "local_shadow_repo")
    local_cfg = repo / ".eos-local" / "cns_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)

    # 1. Path traversal '..' in cns_local_streams.yaml fails closed
    local_cfg.write_text(
        yaml.safe_dump({"streams": [{"id": "dotdot", "path": "a/../specs", "private": True}]}),
        encoding="utf-8",
    )
    with pytest.raises(cns_config.SwarmCNSConfigError, match="Unsafe stream path"):
        cns_config.load_streams_config(repo_root=repo)

    # 2. Overlapping default discovery specs/EPIC_* root fails closed even when cns_repo_config.yaml omits 'streams'
    local_cfg.write_text(
        yaml.safe_dump({"streams": [{"id": "sneak_specs", "path": "specs/EPIC_033_GOV", "private": True}]}),
        encoding="utf-8",
    )
    with pytest.raises(cns_config.SwarmCNSConfigError, match="overlaps default delivery_epic root"):
        cns_config.load_streams_config(repo_root=repo)
