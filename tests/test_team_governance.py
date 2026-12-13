"""Unit tests for EPIC_002_SEC team governance config, identity resolution, and policy matrix (S3-01 & S2-01)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_config  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _sample_multi_user_cfg(**overrides: object) -> dict:
    team = {
        "mode": "multi_user",
        "leader": "alice",
        "messaging_policy": "moderated",
        "require_signed_board": True,
        "allowed_signers_file": "eos/allowed_signers",
        "members": [
            {
                "uid": "u-alice",
                "handle": "alice",
                "aliases": ["alice_old"],
                "role": "leader",
                "git_emails": ["Alice@Example.com"],
                "display_name": "Alice Leader",
            },
            {
                "uid": "u-bob",
                "handle": "bob",
                "aliases": ["bobby"],
                "role": "member",
                "git_emails": ["bob@example.com"],
                "display_name": "Bob Member",
            },
            {
                "uid": "u-carol",
                "handle": "carol",
                "role": "contributor",
                "git_emails": ["carol@example.com"],
            },
            {
                "uid": "u-dave",
                "handle": "dave",
                "role": "observer",
                "git_emails": ["dave@example.com"],
            },
        ],
    }
    team.update(overrides)
    return {"team": team}


# ---------------------------------------------------------------------------
# 1. Solo default invisibility
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cfg", [None, {}, {"team": None}, {"team": {}}])
def test_solo_default_invisibility(cfg: dict | None) -> None:
    loaded = cns_config.load_team_config(cfg)
    assert loaded == {
        "mode": "solo",
        "leader": "",
        "messaging_policy": "all_authorized",
        "require_signed_board": False,
        "allowed_signers_file": "eos/allowed_signers",
        "members": [],
    }
    assert cns_config.validate_team_config(cfg) == []
    assert cns_config.is_multi_user_mode(cfg) is False
    assert cns_config.member_authority_rank(loaded, handle="anyone") == 3


# ---------------------------------------------------------------------------
# 2. validate_handle
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("ab", "ab"),
        ("alice", "alice"),
        ("  alice_01-dev  ", "alice_01-dev"),
        ("a" + "b" * 31, "a" + "b" * 31),
    ],
)
def test_validate_handle_valid(raw: str, expected: str) -> None:
    assert cns_config.validate_handle(raw) == expected


@pytest.mark.parametrize(
    "bad_handle",
    [
        "",
        "   ",
        "a",  # too short (1 char)
        "a" + "b" * 32,  # too long (33 chars)
        "Alice",  # uppercase
        "ALICE",  # uppercase
        "1alice",  # leading digit
        "-alice",  # leading dash
        "_alice",  # leading underscore
        "alice.bob",  # dot
        "alice bob",  # space
        "@alice",  # at-sign
        "alice!",  # punctuation
        "alice\nbob",  # newline
    ],
)
def test_validate_handle_rejects_invalid_syntax(bad_handle: str) -> None:
    with pytest.raises(ValueError, match="Invalid handle"):
        cns_config.validate_handle(bad_handle)


def test_validate_handle_rejects_non_string() -> None:
    with pytest.raises(ValueError, match="string"):
        cns_config.validate_handle(None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "reserved",
    sorted(cns_config.RESERVED_HANDLES),
)
def test_validate_handle_rejects_all_reserved_tokens(reserved: str) -> None:
    assert len(cns_config.RESERVED_HANDLES) == 7
    with pytest.raises(ValueError, match="reserved"):
        cns_config.validate_handle(reserved)


# ---------------------------------------------------------------------------
# 3. load_team_config & validate_team_config
# ---------------------------------------------------------------------------


def test_load_and_validate_multi_user_config() -> None:
    cfg = _sample_multi_user_cfg()
    assert cns_config.validate_team_config(cfg) == []
    assert cns_config.is_multi_user_mode(cfg) is True

    loaded = cns_config.load_team_config(cfg)
    assert loaded["mode"] == "multi_user"
    assert loaded["leader"] == "alice"
    assert loaded["messaging_policy"] == "moderated"
    assert loaded["require_signed_board"] is True
    assert loaded["allowed_signers_file"] == "eos/allowed_signers"
    assert len(loaded["members"]) == 4
    assert loaded["members"][0] == {
        "uid": "u-alice",
        "handle": "alice",
        "aliases": ["alice_old"],
        "role": "leader",
        "git_emails": ["alice@example.com"],
        "display_name": "Alice Leader",
    }
    # Defaults applied when optional fields omitted on member
    assert loaded["members"][2]["display_name"] == "carol"
    assert loaded["members"][2]["aliases"] == []

    # Leader referenced by uid also validates cleanly
    cfg_uid_leader = _sample_multi_user_cfg(leader="u-alice")
    assert cns_config.validate_team_config(cfg_uid_leader) == []


def test_validate_team_config_catches_duplicates_and_collisions() -> None:
    # Duplicate handles
    dup_handle = _sample_multi_user_cfg(
        members=[
            {"uid": "u1", "handle": "alice", "role": "leader"},
            {"uid": "u2", "handle": "alice", "role": "member"},
        ]
    )
    errs = cns_config.validate_team_config(dup_handle)
    assert any("handle 'alice' collides" in e for e in errs)

    # Duplicate uids
    dup_uid = _sample_multi_user_cfg(
        members=[
            {"uid": "u1", "handle": "alice", "role": "leader"},
            {"uid": "u1", "handle": "bob", "role": "member"},
        ]
    )
    errs = cns_config.validate_team_config(dup_uid)
    assert any("duplicate uid 'u1'" in e for e in errs)

    # Alias colliding with another member's handle
    alias_vs_handle = _sample_multi_user_cfg(
        members=[
            {"uid": "u1", "handle": "alice", "role": "leader"},
            {"uid": "u2", "handle": "bob", "aliases": ["alice"], "role": "member"},
        ]
    )
    errs = cns_config.validate_team_config(alias_vs_handle)
    assert any("alias 'alice' collides" in e for e in errs)

    # Alias colliding with another member's alias
    alias_vs_alias = _sample_multi_user_cfg(
        members=[
            {"uid": "u1", "handle": "alice", "aliases": ["shared_nick"], "role": "leader"},
            {"uid": "u2", "handle": "bob", "aliases": ["shared_nick"], "role": "member"},
        ]
    )
    errs = cns_config.validate_team_config(alias_vs_alias)
    assert any("alias 'shared_nick' collides" in e for e in errs)

    # Reserved handle in aliases
    reserved_alias = _sample_multi_user_cfg(
        members=[
            {"uid": "u1", "handle": "alice", "aliases": ["admin"], "role": "leader"},
        ]
    )
    errs = cns_config.validate_team_config(reserved_alias)
    assert any("reserved" in e for e in errs)


def test_validate_team_config_catches_invalid_mode_policy_role_and_leader() -> None:
    bad_cfg = _sample_multi_user_cfg(
        mode="federated",
        messaging_policy="open_wild_west",
        leader="missing_person",
        members=[
            {"uid": "u1", "handle": "alice", "role": "superuser"},
        ],
    )
    errs = cns_config.validate_team_config(bad_cfg)
    assert any("team.mode" in e for e in errs)
    assert any("team.messaging_policy" in e for e in errs)
    assert any("invalid role 'superuser'" in e for e in errs)

    missing_leader_cfg = _sample_multi_user_cfg(leader="")
    errs2 = cns_config.validate_team_config(missing_leader_cfg)
    assert any("team.leader is required" in e for e in errs2)

    unknown_leader_cfg = _sample_multi_user_cfg(leader="ghost")
    errs3 = cns_config.validate_team_config(unknown_leader_cfg)
    assert any("must match an existing member handle or uid" in e for e in errs3)


# ---------------------------------------------------------------------------
# 4. find_team_member & member_authority_rank
# ---------------------------------------------------------------------------


def test_find_team_member_and_authority_rank() -> None:
    team_cfg = cns_config.load_team_config(_sample_multi_user_cfg())

    assert cns_config.find_team_member(team_cfg, uid="U-ALICE")["handle"] == "alice"  # type: ignore[index]
    assert cns_config.find_team_member(team_cfg, handle="BOB")["uid"] == "u-bob"  # type: ignore[index]
    assert cns_config.find_team_member(team_cfg, handle="ALICE_OLD")["uid"] == "u-alice"  # type: ignore[index]
    assert cns_config.find_team_member(team_cfg, email="CAROL@EXAMPLE.COM")["handle"] == "carol"  # type: ignore[index]
    assert cns_config.find_team_member(team_cfg, handle="nobody") is None

    assert cns_config.member_authority_rank(team_cfg, handle="alice") == 3
    assert cns_config.member_authority_rank(team_cfg, uid="u-bob") == 2
    assert cns_config.member_authority_rank(team_cfg, handle="carol") == 1
    assert cns_config.member_authority_rank(team_cfg, handle="dave") == 0
    assert cns_config.member_authority_rank(team_cfg, handle="stranger") == -1


# ---------------------------------------------------------------------------
# 5. resolve_local_identity precedence & read-only git behavior
# ---------------------------------------------------------------------------


def test_resolve_local_identity_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".cns").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)

    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Carol Contributor")
    _git(repo, "config", "user.email", "carol@example.com")

    cfg = _sample_multi_user_cfg()

    # Solo fallback when cfg is empty and no identity files exist
    solo_ident = cns_config.resolve_local_identity(repo, {})
    assert solo_ident["handle"] == "owner"
    assert solo_ident["role"] == "leader"
    assert solo_ident["source"] == "solo_fallback"

    # Chat-only ~/.cns/settings.json without identity keys falls through to git email
    settings_path = fake_home / ".cns" / "settings.json"
    settings_path.write_text(json.dumps({"provider": "local", "model": "qwen"}), encoding="utf-8")
    git_ident = cns_config.resolve_local_identity(repo, cfg)
    assert git_ident == {
        "uid": "u-carol",
        "handle": "carol",
        "display_name": "carol",
        "role": "contributor",
        "source": "git_config",
    }

    # Tier 2: ~/.cns/settings.json overrides git config email
    settings_path.write_text(
        json.dumps({"provider": "local", "identity": {"handle": "bob"}}),
        encoding="utf-8",
    )
    global_ident = cns_config.resolve_local_identity(repo, cfg)
    assert global_ident == {
        "uid": "u-bob",
        "handle": "bob",
        "display_name": "Bob Member",
        "role": "member",
        "source": str(settings_path.resolve()),
    }

    # Tier 1: .cns-local/identity.json overrides ~/.cns/settings.json
    local_id_path = repo / ".cns-local" / "identity.json"
    local_id_path.parent.mkdir(parents=True)
    local_id_path.write_text(
        json.dumps({"uid": "u-alice", "role": "observer"}),  # cannot override member role
        encoding="utf-8",
    )
    local_ident = cns_config.resolve_local_identity(repo, cfg)
    assert local_ident == {
        "uid": "u-alice",
        "handle": "alice",
        "display_name": "Alice Leader",
        "role": "leader",
        "source": ".cns-local/identity.json",
    }

    # Verify git config was not mutated
    assert _git(repo, "config", "--get", "user.email").stdout.strip() == "carol@example.com"
    assert _git(repo, "config", "--get", "user.name").stdout.strip() == "Carol Contributor"


def test_resolve_local_identity_os_user_and_unmatched_multi_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_home = tmp_path / "home"
    (fake_home / ".cns").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)

    repo = tmp_path / "repo"
    (repo / "eos").mkdir(parents=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        "team:\n"
        "  mode: multi_user\n"
        "  leader: alice\n"
        "  members:\n"
        "    - uid: u-alice\n"
        "      handle: alice\n"
        "      role: leader\n"
        "    - uid: u-bob\n"
        "      handle: bob\n"
        "      role: member\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(cns_config.getpass, "getuser", lambda: "bob")
    os_ident = cns_config.resolve_local_identity(repo)
    assert os_ident["uid"] == "u-bob"
    assert os_ident["handle"] == "bob"
    assert os_ident["role"] == "member"
    assert os_ident["source"] == "os_user"

    # Unmatched user in multi_user mode fails closed with role="unknown"
    monkeypatch.setattr(cns_config.getpass, "getuser", lambda: "Random.User")
    unmatched = cns_config.resolve_local_identity(repo)
    assert unmatched["handle"] == "random-user"
    assert unmatched["role"] == "unknown"
    assert unmatched["source"] == "unmatched"


# ---------------------------------------------------------------------------
# 6. get_protected_paths
# ---------------------------------------------------------------------------


def test_get_protected_paths() -> None:
    assert cns_config.get_protected_paths(None) == cns_config.DEFAULT_PROTECTED_PATHS
    assert cns_config.get_protected_paths({}) == cns_config.DEFAULT_PROTECTED_PATHS
    assert cns_config.get_protected_paths({"security": {}}) == cns_config.DEFAULT_PROTECTED_PATHS
    assert cns_config.get_protected_paths({"security": {"protected_paths": []}}) == cns_config.DEFAULT_PROTECTED_PATHS

    custom = cns_config.get_protected_paths(
        {"security": {"protected_paths": ["eos/**", "secrets/**", "eos/**"]}}
    )
    assert custom == ("eos/**", "secrets/**")


# ---------------------------------------------------------------------------
# 7. Exhaustive finite messaging policy matrix & authority helpers
# ---------------------------------------------------------------------------


def test_evaluate_messaging_policy_exhaustive_truth_table() -> None:
    expected = {
        # leader: always approved under every valid policy
        ("leader", "all_authorized", True): "approved",
        ("leader", "all_authorized", False): "approved",
        ("leader", "moderated", True): "approved",
        ("leader", "moderated", False): "approved",
        ("leader", "leader_only", True): "approved",
        ("leader", "leader_only", False): "approved",
        # member
        ("member", "all_authorized", True): "approved",
        ("member", "all_authorized", False): "approved",
        ("member", "moderated", True): "pending_moderation",
        ("member", "moderated", False): "pending_moderation",
        ("member", "leader_only", True): "denied",
        ("member", "leader_only", False): "pending_moderation",
        # contributor
        ("contributor", "all_authorized", True): "approved",
        ("contributor", "all_authorized", False): "approved",
        ("contributor", "moderated", True): "pending_moderation",
        ("contributor", "moderated", False): "pending_moderation",
        ("contributor", "leader_only", True): "denied",
        ("contributor", "leader_only", False): "pending_moderation",
        # observer: always denied
        ("observer", "all_authorized", True): "denied",
        ("observer", "all_authorized", False): "denied",
        ("observer", "moderated", True): "denied",
        ("observer", "moderated", False): "denied",
        ("observer", "leader_only", True): "denied",
        ("observer", "leader_only", False): "denied",
    }

    for role in cns_config.VALID_TEAM_ROLES:
        for policy in cns_config.VALID_MESSAGING_POLICIES:
            for is_broadcast in (True, False):
                assert (
                    cns_config.evaluate_messaging_policy(
                        role, policy, is_broadcast=is_broadcast
                    )
                    == expected[(role, policy, is_broadcast)]
                )

    # Unknown roles and unknown policies always fail closed to "denied"
    for bad_role in ("unknown", "", "superuser"):
        for policy in (*cns_config.VALID_MESSAGING_POLICIES, "unknown_policy", ""):
            for is_broadcast in (True, False):
                assert (
                    cns_config.evaluate_messaging_policy(
                        bad_role, policy, is_broadcast=is_broadcast
                    )
                    == "denied"
                )

    for role in cns_config.VALID_TEAM_ROLES:
        for is_broadcast in (True, False):
            assert (
                cns_config.evaluate_messaging_policy(
                    role, "unknown_policy", is_broadcast=is_broadcast
                )
                == "denied"
            )


def test_moderation_and_pause_authority_helpers() -> None:
    assert cns_config.can_approve_moderation("leader") is True
    assert cns_config.can_override_pause("leader") is True

    for non_leader in ("member", "contributor", "observer", "unknown", ""):
        assert cns_config.can_approve_moderation(non_leader) is False
        assert cns_config.can_override_pause(non_leader) is False
