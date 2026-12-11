"""Tests for optional pure-stdlib Remote Git CAS Leases (`framework/eos_remote_leases.py`)
and the 256-state `evaluate_remote_cas_lease_gate()` matrix for Lean 4 #61.
"""

from __future__ import annotations

import ast
import itertools
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import eos_remote_leases as erl  # noqa: E402
import eos_trust  # noqa: E402
import install as install_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_bare_remote_and_two_clones(
    tmp_path: Path,
    *,
    remote_enabled: bool = True,
) -> tuple[Path, Path, Path]:
    bare = tmp_path / "remote.git"
    seed = tmp_path / "seed"
    worker_a = tmp_path / "worker-a"
    worker_b = tmp_path / "worker-b"

    subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(bare), str(seed)], check=True, capture_output=True)
    _git(seed, "config", "user.name", "seed")
    _git(seed, "config", "user.email", "seed@example.com")

    eos_dir = seed / "eos"
    eos_dir.mkdir(parents=True, exist_ok=True)
    (eos_dir / "eos_repo_config.yaml").write_text(
        f"leases:\n  remote_enabled: {'true' if remote_enabled else 'false'}\n  remote: origin\n  ttl_seconds: 1800\n",
        encoding="utf-8",
    )
    (seed / "README.md").write_text("remote lease test repo\n", encoding="utf-8")
    _git(seed, "add", "eos/eos_repo_config.yaml", "README.md")
    _git(seed, "commit", "-m", "initial commit")
    _git(seed, "push", "origin", "HEAD")

    subprocess.run(["git", "clone", str(bare), str(worker_a)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(bare), str(worker_b)], check=True, capture_output=True)
    return bare, worker_a, worker_b


# ---------------------------------------------------------------------------
# 1. Pure-Stdlib Isolation & Packaging Registration
# ---------------------------------------------------------------------------


def test_remote_leases_zero_http_socket_urllib_and_registered() -> None:
    src_path = FRAMEWORK / "eos_remote_leases.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    banned_roots = {"urllib", "http", "socket", "ssl", "requests", "httpx", "aiohttp"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                assert top not in banned_roots, f"Banned import {alias.name!r} in eos_remote_leases.py"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".", 1)[0]
            assert top not in banned_roots, f"Banned from-import {node.module!r} in eos_remote_leases.py"
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec"}
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant):
                    assert kw.value.value is not True

    assert "eos_remote_leases.py" in eos_trust.CORE_REQUIRED_EOS_FILES
    assert "eos_remote_leases.py" in install_mod.REQUIRED_PACKAGED_RUNTIME_ASSETS


# ---------------------------------------------------------------------------
# 2. Validation, Disabled-by-Default & Offline Fallback
# ---------------------------------------------------------------------------


def test_ref_and_parameter_validation_fail_closed(tmp_path: Path) -> None:
    assert erl.lease_ref_for("EPIC_033_GOV", "S1-08") == "refs/eos/leases/EPIC_033_GOV/S1-08"

    bad_segments = [
        "",
        "   ",
        "-leading-dash",
        ".hidden",
        "trailing.",
        "foo.lock",
        "a..b",
        "a/b",
        "a\\b",
        "a b",
        "a\x00b",
        "a@{0}",
        "a~1",
        "a^2",
        "a:b",
        "a*b",
        "a?b",
        "a[0]",
        " S1-08",
    ]
    for bad in bad_segments:
        with pytest.raises(erl.RemoteLeaseValidationError):
            erl.lease_ref_for("EPIC_033_GOV", bad)
        with pytest.raises(erl.RemoteLeaseValidationError):
            erl.lease_ref_for(bad, "S1-08")

    for bad_ref in [
        "refs/heads/main",
        "refs/eos/leases/EPIC_033_GOV",
        "refs/eos/leases/EPIC_033_GOV/S1-08/extra",
        "refs/eos/leases/../S1-08",
        "refs/eos/leases/EPIC_033_GOV/-S1-08",
        "refs/eos/leases/EPIC_033_GOV/S1-08@{1}",
    ]:
        with pytest.raises(erl.RemoteLeaseValidationError):
            erl.validate_lease_ref(bad_ref)

    for bad_remote in ["", "-origin", "ori gin", "origin..x", "https://example.com/repo.git", "a/b"]:
        with pytest.raises(erl.RemoteLeaseValidationError):
            erl.validate_remote_name(bad_remote)

    repo = tmp_path / "repo"
    repo.mkdir()
    for bad_ttl in [59, 86401, True, "1800"]:
        with pytest.raises(erl.RemoteLeaseValidationError):
            erl.acquire_remote_lease(repo, "EPIC_033_GOV", "S1-08", holder="w1", ttl_seconds=bad_ttl)  # type: ignore[arg-type]

    for bad_tok in [0, -1, True, "1"]:
        with pytest.raises(erl.RemoteLeaseValidationError):
            erl.verify_fencing_token(repo, "EPIC_033_GOV", "S1-08", holder="w1", fencing_token=bad_tok)  # type: ignore[arg-type]


def test_disabled_by_default_and_offline_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bare_off, worker_off, _ = _init_bare_remote_and_two_clones(tmp_path / "disabled_case", remote_enabled=False)

    # Empty repo without config also defaults to disabled
    bare_empty = tmp_path / "no_cfg"
    bare_empty.mkdir()
    assert erl.load_remote_lease_config(bare_empty)["remote_enabled"] is False
    assert erl.load_remote_lease_config(worker_off)["remote_enabled"] is False

    # Disabled mode must perform zero git invocations
    def _fail_git(*_args, **_kwargs):
        raise AssertionError("Git must not be invoked when remote_enabled is False")

    monkeypatch.setattr(erl, "_run_git", _fail_git)

    acq = erl.acquire_remote_lease(worker_off, "EPIC_033_GOV", "S1-08", holder="worker-a", now_epoch=1000)
    assert acq["ok"] is False
    assert acq["remote_enabled"] is False
    assert acq["fallback"] == "local_only"
    assert acq["decision"] == "deny_remote_disabled"

    insp = erl.inspect_remote_lease(worker_off, "EPIC_033_GOV", "S1-08", now_epoch=1000)
    assert insp["ok"] is True
    assert insp["remote_enabled"] is False
    assert insp["fallback"] == "local_only"
    assert insp["exists"] is False

    ver = erl.verify_fencing_token(worker_off, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=1, now_epoch=1000)
    assert ver["ok"] is False
    assert ver["valid"] is False
    assert ver["code"] == "deny_remote_disabled"

    monkeypatch.undo()
    # Offline remote when remote_enabled=True -> inspect reports offline fallback; mutating/verify fail closed
    _, worker_on, _ = _init_bare_remote_and_two_clones(tmp_path / "offline_case", remote_enabled=True)
    _git(worker_on, "remote", "set-url", "origin", str(tmp_path / "missing_remote.git"))

    insp_off = erl.inspect_remote_lease(worker_on, "EPIC_033_GOV", "S1-08", now_epoch=1000)
    assert insp_off["ok"] is False
    assert insp_off["offline"] is True
    assert insp_off["fallback"] == "local_only"

    ver_off = erl.verify_fencing_token(worker_on, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=1, now_epoch=1000)
    assert ver_off["ok"] is False
    assert ver_off["valid"] is False
    assert ver_off["offline"] is True
    assert ver_off["code"] == "remote_offline"

    with pytest.raises(erl.RemoteLeaseOfflineError):
        erl.acquire_remote_lease(worker_on, "EPIC_033_GOV", "S1-08", holder="worker-a", now_epoch=1000)


# ---------------------------------------------------------------------------
# 3. Real Bare-Repo CAS Lifecycle, Races, Expiry Takeover & Human Revoke
# ---------------------------------------------------------------------------


def test_real_bare_repo_cas_acquire_race_renew_expiry_release_revoke(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _bare, worker_a, worker_b = _init_bare_remote_and_two_clones(tmp_path, remote_enabled=True)

    # 1. Worker-A acquires initial lease (fencing_token=1, TTL=600)
    res_a = erl.acquire_remote_lease(
        worker_a,
        "EPIC_033_GOV",
        "S1-08",
        holder="worker-a",
        ttl_seconds=600,
        now_epoch=1000,
    )
    assert res_a["ok"] is True
    assert res_a["decision"] == "allow_acquire"
    assert res_a["fencing_token"] == 1
    assert res_a["ref"] == "refs/eos/leases/EPIC_033_GOV/S1-08"
    assert res_a["lease"]["status"] == "active"
    assert res_a["lease"]["holder"] == "worker-a"
    assert res_a["lease"]["schema_version"] == erl.SCHEMA_VERSION

    # Working trees of both clones remain completely clean (zero checkout mutation)
    assert _git(worker_a, "status", "--porcelain") == ""
    assert _git(worker_b, "status", "--porcelain") == ""

    # 2. Worker-B sees active unexpired lease and fails closed with LeaseConflictError
    with pytest.raises(erl.LeaseConflictError) as exc_held:
        erl.acquire_remote_lease(
            worker_b,
            "EPIC_033_GOV",
            "S1-08",
            holder="worker-b",
            ttl_seconds=600,
            now_epoch=1100,
        )
    assert exc_held.value.code == "active_lease_held"

    # 3. True concurrent CAS race simulation: Worker-B probes "" before Worker-A's commit,
    #    then --force-with-lease=refs/eos/leases/...: MUST reject Worker-B's push!
    real_ls_remote = erl._ls_remote_lease_oid
    monkeypatch.setattr(erl, "_ls_remote_lease_oid", lambda *_args, **_kwargs: "")
    with pytest.raises(erl.LeaseConflictError) as exc_race:
        erl.acquire_remote_lease(
            worker_b,
            "EPIC_033_GOV",
            "S1-08",
            holder="worker-b",
            ttl_seconds=600,
            now_epoch=1100,
        )
    assert exc_race.value.code == "cas_conflict"
    monkeypatch.setattr(erl, "_ls_remote_lease_oid", real_ls_remote)

    # 4. Worker-B verify fails; Worker-A verify succeeds
    assert erl.verify_fencing_token(worker_b, "EPIC_033_GOV", "S1-08", holder="worker-b", fencing_token=1, now_epoch=1100)["valid"] is False
    assert erl.verify_fencing_token(worker_a, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=99, now_epoch=1100)["valid"] is False
    assert erl.verify_fencing_token(worker_b, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=1, now_epoch=1100)["valid"] is True

    # 5. Renew with wrong holder or stale token fails; matching holder + token succeeds (keeps token=1)
    with pytest.raises(erl.LeaseConflictError):
        erl.renew_remote_lease(worker_b, "EPIC_033_GOV", "S1-08", holder="worker-b", fencing_token=1, now_epoch=1200)
    with pytest.raises(erl.LeaseConflictError):
        erl.renew_remote_lease(worker_a, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=2, now_epoch=1200)

    res_renew = erl.renew_remote_lease(
        worker_a,
        "EPIC_033_GOV",
        "S1-08",
        holder="worker-a",
        fencing_token=1,
        ttl_seconds=600,
        now_epoch=1200,
    )
    assert res_renew["ok"] is True
    assert res_renew["fencing_token"] == 1
    assert res_renew["lease"]["expires_at_epoch"] == 1800.0

    # 6. After TTL expiry (now_epoch=1801), Worker-A cannot renew; Worker-B takes over with fencing_token 1 -> 2
    insp_exp = erl.inspect_remote_lease(worker_b, "EPIC_033_GOV", "S1-08", now_epoch=1801)
    assert insp_exp["exists"] is True
    assert insp_exp["is_expired"] is True
    assert insp_exp["active_and_unexpired"] is False

    with pytest.raises(erl.RemoteLeaseStateError) as exc_exp:
        erl.renew_remote_lease(worker_a, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=1, now_epoch=1801)
    assert exc_exp.value.code == "lease_expired"

    res_b = erl.acquire_remote_lease(
        worker_b,
        "EPIC_033_GOV",
        "S1-08",
        holder="worker-b",
        ttl_seconds=600,
        now_epoch=1801,
    )
    assert res_b["ok"] is True
    assert res_b["fencing_token"] == 2
    assert res_b["lease"]["holder"] == "worker-b"
    assert res_b["lease_id"] != res_a["lease_id"]

    # Worker-A's old token=1 fails fencing verification; Worker-B's token=2 passes
    assert erl.verify_fencing_token(worker_a, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=1, now_epoch=1850)["valid"] is False
    assert erl.verify_fencing_token(worker_a, "EPIC_033_GOV", "S1-08", holder="worker-b", fencing_token=2, now_epoch=1850)["valid"] is True

    # 7. Non-human revoke MUST be denied; human revoke without reason MUST be denied
    with pytest.raises(erl.RemoteLeasePermissionError) as exc_nonhuman:
        erl.revoke_remote_lease(
            worker_a,
            "EPIC_033_GOV",
            "S1-08",
            actor="agent-x",
            actor_kind="agent",
            reason="trying to steal",
            now_epoch=1900,
        )
    assert exc_nonhuman.value.code == "deny_revoke_requires_human"

    with pytest.raises(erl.RemoteLeaseValidationError) as exc_noreason:
        erl.revoke_remote_lease(
            worker_a,
            "EPIC_033_GOV",
            "S1-08",
            actor="maintainer",
            actor_kind="human",
            reason="   ",
            now_epoch=1900,
        )
    assert exc_noreason.value.code == "deny_missing_revoke_reason"

    # 8. Human maintainer revoke succeeds, bumps fencing_token (2 -> 3), blocks Worker-B renew/verify
    res_rev = erl.revoke_remote_lease(
        worker_a,
        "EPIC_033_GOV",
        "S1-08",
        actor="maintainer",
        actor_kind="human",
        reason="Stalled host recovery",
        now_epoch=1900,
    )
    assert res_rev["ok"] is True
    assert res_rev["decision"] == "allow_revoke"
    assert res_rev["fencing_token"] == 3
    assert res_rev["lease"]["status"] == "revoked"
    assert res_rev["lease"]["revoked_by"] == "maintainer"
    assert res_rev["lease"]["revoke_reason"] == "Stalled host recovery"

    with pytest.raises(erl.RemoteLeaseStateError) as exc_rev_renew:
        erl.renew_remote_lease(worker_b, "EPIC_033_GOV", "S1-08", holder="worker-b", fencing_token=2, now_epoch=1910)
    assert exc_rev_renew.value.code == "lease_revoked"

    ver_after_rev = erl.verify_fencing_token(worker_b, "EPIC_033_GOV", "S1-08", holder="worker-b", fencing_token=2, now_epoch=1910)
    assert ver_after_rev["valid"] is False
    assert ver_after_rev["code"] == "lease_revoked"

    # 9. Fresh claim after revocation bumps fencing_token 3 -> 4, then clean release
    res_a2 = erl.acquire_remote_lease(
        worker_a,
        "EPIC_033_GOV",
        "S1-08",
        holder="worker-a",
        ttl_seconds=600,
        now_epoch=1950,
    )
    assert res_a2["fencing_token"] == 4
    res_rel = erl.release_remote_lease(
        worker_a,
        "EPIC_033_GOV",
        "S1-08",
        holder="worker-a",
        fencing_token=4,
        now_epoch=1960,
    )
    assert res_rel["ok"] is True
    assert res_rel["decision"] == "allow_release"
    assert res_rel["lease"]["status"] == "released"
    assert erl.verify_fencing_token(worker_a, "EPIC_033_GOV", "S1-08", holder="worker-a", fencing_token=4, now_epoch=1965)["code"] == "lease_released"


def test_default_remote_and_ttl_resolved_from_repo_config(tmp_path: Path) -> None:
    bare = tmp_path / "upstream.git"
    seed = tmp_path / "seed"
    worker = tmp_path / "worker"

    subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(bare), str(seed)], check=True, capture_output=True)
    _git(seed, "config", "user.name", "seed")
    _git(seed, "config", "user.email", "seed@example.com")

    (seed / "eos").mkdir(parents=True, exist_ok=True)
    (seed / "eos" / "eos_repo_config.yaml").write_text(
        "leases:\n  remote_enabled: true\n  remote: upstream\n  ttl_seconds: 900\n",
        encoding="utf-8",
    )
    (seed / "README.md").write_text("config remote & ttl test\n", encoding="utf-8")
    _git(seed, "add", "eos/eos_repo_config.yaml", "README.md")
    _git(seed, "commit", "-m", "init")
    _git(seed, "push", "origin", "HEAD")

    subprocess.run(["git", "clone", "--origin", "upstream", str(bare), str(worker)], check=True, capture_output=True)

    # Acquire with remote=None, ttl_seconds=None -> resolves upstream & 900 from eos_repo_config.yaml
    acq = erl.acquire_remote_lease(worker, "EPIC_033_GOV", "S1-11", holder="w-cfg", now_epoch=1000)
    assert acq["ok"] is True
    assert acq["remote"] == "upstream"
    assert acq["lease"]["ttl_seconds"] == 900
    assert acq["lease"]["expires_at_epoch"] == 1900.0

    insp = erl.inspect_remote_lease(worker, "EPIC_033_GOV", "S1-11", now_epoch=1100)
    assert insp["ok"] is True
    assert insp["remote"] == "upstream"
    assert insp["active_and_unexpired"] is True

    ver = erl.verify_fencing_token(worker, "EPIC_033_GOV", "S1-11", holder="w-cfg", fencing_token=1, now_epoch=1100)
    assert ver["valid"] is True
    assert ver["remote"] == "upstream"

    ren = erl.renew_remote_lease(worker, "EPIC_033_GOV", "S1-11", holder="w-cfg", fencing_token=1, now_epoch=1200)
    assert ren["ok"] is True
    assert ren["remote"] == "upstream"
    assert ren["lease"]["ttl_seconds"] == 900
    assert ren["lease"]["expires_at_epoch"] == 2100.0

    rel = erl.release_remote_lease(worker, "EPIC_033_GOV", "S1-11", holder="w-cfg", fencing_token=1, now_epoch=1250)
    assert rel["ok"] is True
    assert rel["remote"] == "upstream"

    rev = erl.revoke_remote_lease(
        worker,
        "EPIC_033_GOV",
        "S1-11",
        actor="maintainer",
        actor_kind="human",
        reason="Config remote test",
        now_epoch=1300,
    )
    assert rev["ok"] is True
    assert rev["remote"] == "upstream"


def test_fetch_and_parse_lease_rejects_mismatched_epic_or_card_payload(tmp_path: Path) -> None:
    bare, worker_a, worker_b = _init_bare_remote_and_two_clones(tmp_path, remote_enabled=True)

    # Acquire legitimate lease on EPIC_033_GOV/S1-08
    erl.acquire_remote_lease(worker_a, "EPIC_033_GOV", "S1-08", holder="worker-a", now_epoch=1000)

    # Copy that commit object under a DIFFERENT ref (EPIC_033_GOV/S1-99) to simulate spoofed ref->blob mismatch
    spoof_oid = _git(bare, "rev-parse", "refs/eos/leases/EPIC_033_GOV/S1-08")
    _git(bare, "update-ref", "refs/eos/leases/EPIC_033_GOV/S1-99", spoof_oid)

    with pytest.raises(erl.RemoteLeaseStateError) as exc_insp:
        erl.inspect_remote_lease(worker_b, "EPIC_033_GOV", "S1-99", now_epoch=1100)
    assert exc_insp.value.code == "lease_identity_mismatch"

    with pytest.raises(erl.RemoteLeaseStateError) as exc_acq:
        erl.acquire_remote_lease(worker_b, "EPIC_033_GOV", "S1-99", holder="worker-b", now_epoch=1100)
    assert exc_acq.value.code == "lease_identity_mismatch"

    with pytest.raises(erl.RemoteLeaseStateError) as exc_ren:
        erl.renew_remote_lease(worker_b, "EPIC_033_GOV", "S1-99", holder="worker-a", fencing_token=1, now_epoch=1100)
    assert exc_ren.value.code == "lease_identity_mismatch"

    with pytest.raises(erl.RemoteLeaseStateError) as exc_rel:
        erl.release_remote_lease(worker_b, "EPIC_033_GOV", "S1-99", holder="worker-a", fencing_token=1, now_epoch=1100)
    assert exc_rel.value.code == "lease_identity_mismatch"

    with pytest.raises(erl.RemoteLeaseStateError) as exc_rev:
        erl.revoke_remote_lease(
            worker_b,
            "EPIC_033_GOV",
            "S1-99",
            actor="maintainer",
            actor_kind="human",
            reason="Cleanup spoof",
            now_epoch=1100,
        )
    assert exc_rev.value.code == "lease_identity_mismatch"

    ver = erl.verify_fencing_token(worker_b, "EPIC_033_GOV", "S1-99", holder="worker-a", fencing_token=1, now_epoch=1100)
    assert ver["ok"] is False
    assert ver["valid"] is False
    assert ver["code"] == "lease_identity_mismatch"

    with pytest.raises(erl.RemoteLeaseStateError) as exc_ver:
        erl.verify_fencing_token(
            worker_b,
            "EPIC_033_GOV",
            "S1-99",
            holder="worker-a",
            fencing_token=1,
            now_epoch=1100,
            raise_on_fail=True,
        )
    assert exc_ver.value.code == "lease_identity_mismatch"


# ---------------------------------------------------------------------------
# 4. Exhaustive 256-State Gate Matrix (Lean 4 #61 Parity)
# ---------------------------------------------------------------------------


def test_evaluate_remote_cas_lease_gate_exhaustive_256_states() -> None:
    seen_decisions: set[str] = set()
    state_count = 0

    for (
        op,
        remote_enabled,
        cas_oid_matches,
        lease_active_and_unexpired,
        caller_matches_holder_and_token,
        is_human_maintainer,
        has_valid_reason,
    ) in itertools.product(
        erl.REMOTE_CAS_LEASE_OPS,
        (False, True),
        (False, True),
        (False, True),
        (False, True),
        (False, True),
        (False, True),
    ):
        state_count += 1
        dec = erl.evaluate_remote_cas_lease_gate(
            op,
            remote_enabled,
            cas_oid_matches,
            lease_active_and_unexpired,
            caller_matches_holder_and_token,
            is_human_maintainer,
            has_valid_reason,
        )
        assert dec in erl.REMOTE_CAS_LEASE_DECISIONS
        seen_decisions.add(dec)

        if not remote_enabled:
            assert dec == "deny_remote_disabled"
        elif not cas_oid_matches:
            assert dec == "deny_cas_conflict"

        if op == "acquire" and lease_active_and_unexpired:
            assert dec != "allow_acquire"
        if op in ("renew", "release"):
            if not lease_active_and_unexpired or not caller_matches_holder_and_token:
                assert not dec.startswith("allow_")
        if op == "revoke":
            if not is_human_maintainer or not has_valid_reason:
                assert dec != "allow_revoke"

    assert state_count == 256
    assert seen_decisions == set(erl.REMOTE_CAS_LEASE_DECISIONS)

    with pytest.raises(ValueError):
        erl.evaluate_remote_cas_lease_gate("unknown", True, True, True, True, True, True)
