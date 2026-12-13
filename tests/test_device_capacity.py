"""Tests for pure-stdlib Device Capacity Profile & pre-claim guard (S2-03)."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "framework"))
import cns_config
import cns_device
import epic as epic_mod


def _fake_completed(stdout: str = "", returncode: int = 0) -> SimpleNamespace:
    return SimpleNamespace(stdout=stdout, stderr="", returncode=returncode)


def test_pure_stdlib_no_psutil(monkeypatch):
    """cns_device works even when psutil is unavailable."""
    monkeypatch.setitem(sys.modules, "psutil", None)
    assert "psutil" not in cns_device.__dict__
    errs = cns_device.validate_card_resources({"tier": "standard", "min_ram_gb": 8})
    assert errs == []


def test_detect_device_profile_without_docker_or_gpu(monkeypatch, tmp_path):
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if cmd[:2] == ["sysctl", "-n"] and cmd[2] == "hw.memsize":
            return _fake_completed(str(32 * (1024 ** 3)) + "\n", 0)
        raise AssertionError(f"unexpected subprocess call: {cmd}")

    monkeypatch.setattr(cns_device.subprocess, "run", fake_run)
    profile = cns_device.detect_device_profile(
        tmp_path, check_docker=False, check_gpu=False
    )

    assert profile["cpu_cores"] >= 1
    assert profile["disk_free_gb"] is not None and profile["disk_free_gb"] >= 0
    assert profile["gpu"] == {"available": False, "name": None, "vram_gb": None}
    assert profile["docker_available"] is None
    assert profile["max_tier"] == "unrestricted"
    assert isinstance(profile["detected_at"], str) and profile["detected_at"].endswith("Z")
    assert isinstance(profile["detected_epoch"], float)
    assert isinstance(profile["hostname"], str) and profile["hostname"]
    assert isinstance(profile["platform"], str) and profile["platform"]
    assert all("docker" not in c for c in calls)


def test_detect_docker_probe_timeout_and_success(monkeypatch, tmp_path):
    seen_timeouts: list[float | None] = []

    def fake_run_ok(cmd, **kwargs):
        if cmd == ["docker", "info"]:
            seen_timeouts.append(kwargs.get("timeout"))
            return _fake_completed("Server Version: 26.0\n", 0)
        if cmd[:2] == ["sysctl", "-n"] and cmd[2] == "hw.memsize":
            return _fake_completed(str(16 * (1024 ** 3)) + "\n", 0)
        return _fake_completed("", 1)

    monkeypatch.setattr(cns_device.subprocess, "run", fake_run_ok)
    prof_ok = cns_device.detect_device_profile(tmp_path, check_docker=True, check_gpu=False)
    assert prof_ok["docker_available"] is True
    assert seen_timeouts == [1]

    def fake_run_timeout(cmd, **kwargs):
        if cmd == ["docker", "info"]:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=1)
        return _fake_completed("", 1)

    monkeypatch.setattr(cns_device.subprocess, "run", fake_run_timeout)
    prof_timeout = cns_device.detect_device_profile(tmp_path, check_docker=True, check_gpu=False)
    assert prof_timeout["docker_available"] is False


def test_detect_ram_linux_sysconf_and_fallback(monkeypatch):
    monkeypatch.setattr(cns_device.sys, "platform", "linux")
    monkeypatch.setattr(
        cns_device.os,
        "sysconf",
        lambda name: 4096 if name == "SC_PAGE_SIZE" else (4 * 1024 * 1024),
        raising=False,
    )
    assert cns_device._detect_ram_gb() == 16.0

    def broken_sysconf(_name):
        raise ValueError("unsupported")

    monkeypatch.setattr(cns_device.os, "sysconf", broken_sysconf, raising=False)
    assert cns_device._detect_ram_gb() is None


def test_detect_gpu_nvidia_smi_and_apple_silicon(monkeypatch):
    def fake_nvidia(cmd, **kwargs):
        if cmd[0] == "nvidia-smi":
            return _fake_completed("NVIDIA RTX 4090, 24564\n", 0)
        return _fake_completed("", 1)

    monkeypatch.setattr(cns_device.subprocess, "run", fake_nvidia)
    gpu = cns_device._detect_gpu()
    assert gpu["available"] is True
    assert gpu["name"] == "NVIDIA RTX 4090"
    assert gpu["vram_gb"] == round(24564 / 1024.0, 2)

    monkeypatch.setattr(cns_device.sys, "platform", "darwin")

    def fake_apple(cmd, **kwargs):
        if cmd[0] == "nvidia-smi":
            raise FileNotFoundError("nvidia-smi")
        if cmd == ["sysctl", "-n", "machdep.cpu.brand_string"]:
            return _fake_completed("Apple M4 Max\n", 0)
        if cmd == ["system_profiler", "SPDisplaysDataType"]:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=2)
        return _fake_completed("", 1)

    monkeypatch.setattr(cns_device.subprocess, "run", fake_apple)
    apple_gpu = cns_device._detect_gpu()
    assert apple_gpu == {"available": True, "name": "Apple M4 Max", "vram_gb": None}


def test_save_device_profile_permissions_0600(monkeypatch, tmp_path):
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    target = cns_device.save_device_profile({"cpu_cores": 8, "max_tier": "unrestricted"})
    assert target == tmp_path / ".cns" / "device_profile.json"
    assert target.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert json.loads(target.read_text(encoding="utf-8"))["cpu_cores"] == 8


def test_load_effective_device_profile_cache_hit_and_allow_detect_false(monkeypatch, tmp_path):
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    home.mkdir()
    repo.mkdir()
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    docker_calls: list[list[str]] = []

    def tracking_run(cmd, **kwargs):
        if cmd and cmd[0] == "docker":
            docker_calls.append(list(cmd))
            return _fake_completed("", 0)
        if cmd[:2] == ["sysctl", "-n"] and cmd[2] == "hw.memsize":
            return _fake_completed(str(16 * (1024 ** 3)) + "\n", 0)
        return _fake_completed("", 1)

    monkeypatch.setattr(cns_device.subprocess, "run", tracking_run)

    # 1. No cache + allow_detect=False -> fast stdlib baseline, NO docker probe, NOT saved.
    fast_prof = cns_device.load_effective_device_profile(repo, allow_detect=False)
    assert fast_prof["docker_available"] is None
    assert fast_prof["max_tier"] == "unrestricted"
    assert fast_prof["cpu_cores"] >= 1
    assert docker_calls == []
    assert not (home / ".cns" / "device_profile.json").exists()

    # 2. No cache + allow_detect=True -> detects (with docker) and writes 0o600 cache.
    detected = cns_device.load_effective_device_profile(repo, allow_detect=True)
    assert detected["docker_available"] is True
    assert len(docker_calls) == 1
    assert (home / ".cns" / "device_profile.json").is_file()

    # 3. Valid cache hit -> NEVER invokes docker even when allow_detect=True.
    cached = cns_device.load_effective_device_profile(repo, allow_detect=True)
    assert cached["docker_available"] is True
    assert len(docker_calls) == 1

    # 4. Stale cache + allow_detect=False -> NEVER invokes docker.
    stale_data = dict(cached, detected_epoch=time.time() - 100_000)
    cns_device.save_device_profile(stale_data)
    stale_no_detect = cns_device.load_effective_device_profile(
        repo, allow_detect=False, ttl_seconds=86400
    )
    assert stale_no_detect["docker_available"] is True
    assert len(docker_calls) == 1

    # 5. Stale cache + allow_detect=True -> re-probes docker and refreshes cache.
    refreshed = cns_device.load_effective_device_profile(
        repo, allow_detect=True, ttl_seconds=86400
    )
    assert refreshed["docker_available"] is True
    assert len(docker_calls) == 2


def test_per_repo_local_override_merges_over_global(monkeypatch, tmp_path):
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    home.mkdir()
    (repo / ".eos-local").mkdir(parents=True)
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    cns_device.save_device_profile(
        {
            "cpu_cores": 16,
            "ram_gb": 64.0,
            "disk_free_gb": 500.0,
            "gpu": {"available": True, "name": "RTX 4090", "vram_gb": 24.0},
            "docker_available": True,
            "max_tier": "unrestricted",
            "detected_epoch": time.time(),
        }
    )

    (repo / ".eos-local" / "device_profile.json").write_text(
        json.dumps(
            {
                "max_tier": "standard",
                "ram_gb": 16.0,
                "gpu": {"vram_gb": 8.0},
                "docker_available": False,
            }
        ),
        encoding="utf-8",
    )

    effective = cns_device.load_effective_device_profile(repo, allow_detect=False)
    assert effective["cpu_cores"] == 16
    assert effective["max_tier"] == "standard"
    assert effective["ram_gb"] == 16.0
    assert effective["docker_available"] is False
    assert effective["gpu"] == {"available": True, "name": "RTX 4090", "vram_gb": 8.0}


def test_validate_card_resources():
    assert cns_device.validate_card_resources(None) == []
    assert cns_device.validate_card_resources({}) == []
    assert cns_device.validate_card_resources(
        {
            "tier": "heavy",
            "min_ram_gb": 16,
            "min_disk_gb": 10.5,
            "min_cpu_cores": 4,
            "gpu_required": True,
            "min_vram_gb": 12,
            "docker_required": False,
            "estimated_minutes": 45,
        }
    ) == []

    assert cns_device.validate_card_resources(["bad"]) != []
    assert any("unknown" in e for e in cns_device.validate_card_resources({"bogus": 1}))
    assert any("tier" in e for e in cns_device.validate_card_resources({"tier": "mega"}))
    assert any("min_ram_gb" in e for e in cns_device.validate_card_resources({"min_ram_gb": -1}))
    assert any("min_ram_gb" in e for e in cns_device.validate_card_resources({"min_ram_gb": True}))
    assert any("min_ram_gb" in e for e in cns_device.validate_card_resources({"min_ram_gb": float("nan")}))
    assert any("min_disk_gb" in e for e in cns_device.validate_card_resources({"min_disk_gb": "10"}))
    assert any("min_cpu_cores" in e for e in cns_device.validate_card_resources({"min_cpu_cores": 2.5}))
    assert any("min_cpu_cores" in e for e in cns_device.validate_card_resources({"min_cpu_cores": -2}))
    assert any("gpu_required" in e for e in cns_device.validate_card_resources({"gpu_required": "yes"}))
    assert any("docker_required" in e for e in cns_device.validate_card_resources({"docker_required": 1}))
    assert any("estimated_minutes" in e for e in cns_device.validate_card_resources({"estimated_minutes": -5}))


def test_check_card_capacity_all_constraints_and_solo_default():
    # Fast-path on None / empty
    assert cns_device.check_card_capacity(None, {}) == (True, [])
    assert cns_device.check_card_capacity({}, {"max_tier": "light"}) == (True, [])

    base_profile = {
        "cpu_cores": 8,
        "ram_gb": 16.0,
        "disk_free_gb": 40.0,
        "gpu": {"available": True, "name": "GPU", "vram_gb": 8.0},
        "docker_available": True,
        "max_tier": "unrestricted",
    }

    # Solo max_tier="unrestricted" allows even "gpu" tier cards when hardware suffices
    assert cns_device.check_card_capacity({"tier": "gpu"}, base_profile) == (True, [])

    # Tier cap enforcement
    capped = dict(base_profile, max_tier="standard")
    assert cns_device.check_card_capacity({"tier": "light"}, capped) == (True, [])
    assert cns_device.check_card_capacity({"tier": "standard"}, capped) == (True, [])
    ok, reasons = cns_device.check_card_capacity({"tier": "heavy"}, capped)
    assert not ok and any("max_tier" in r for r in reasons)

    # Numeric constraints
    ok, reasons = cns_device.check_card_capacity({"min_ram_gb": 32}, base_profile)
    assert not ok and any("RAM" in r for r in reasons)

    ok, reasons = cns_device.check_card_capacity({"min_disk_gb": 100}, base_profile)
    assert not ok and any("disk" in r for r in reasons)

    ok, reasons = cns_device.check_card_capacity({"min_cpu_cores": 16}, base_profile)
    assert not ok and any("CPU" in r for r in reasons)

    # GPU and VRAM constraints
    no_gpu = dict(base_profile, gpu={"available": False, "name": None, "vram_gb": None})
    ok, reasons = cns_device.check_card_capacity({"gpu_required": True}, no_gpu)
    assert not ok and any("GPU" in r for r in reasons)

    ok, reasons = cns_device.check_card_capacity({"min_vram_gb": 4}, no_gpu)
    assert not ok and any("VRAM" in r for r in reasons)

    ok, reasons = cns_device.check_card_capacity({"min_vram_gb": 12}, base_profile)
    assert not ok and any("VRAM" in r for r in reasons)
    assert cns_device.check_card_capacity({"min_vram_gb": 8}, base_profile) == (True, [])

    # Unified memory fallback (Apple Silicon vram_gb=None)
    unified = dict(base_profile, ram_gb=32.0, gpu={"available": True, "name": "Apple M4", "vram_gb": None})
    assert cns_device.check_card_capacity({"min_vram_gb": 16}, unified) == (True, [])
    ok, reasons = cns_device.check_card_capacity({"min_vram_gb": 64}, unified)
    assert not ok and any("VRAM" in r for r in reasons)

    # Docker constraint
    no_docker = dict(base_profile, docker_available=False)
    ok, reasons = cns_device.check_card_capacity({"docker_required": True}, no_docker)
    assert not ok and any("Docker" in r for r in reasons)
    unprobed_docker = dict(base_profile, docker_available=None)
    assert cns_device.check_card_capacity({"docker_required": True}, unprobed_docker) == (True, [])


def test_capacity_exceeded_error_and_format():
    err = cns_device.CapacityExceededError(
        "S2-09",
        ["requires >= 64 GB RAM, device has 16.0 GB"],
        required={"min_ram_gb": 64},
        profile={"ram_gb": 16.0},
    )
    assert isinstance(err, RuntimeError)
    assert err.card_id == "S2-09"
    assert err.reasons == ["requires >= 64 GB RAM, device has 16.0 GB"]
    assert err.required == {"min_ram_gb": 64}
    assert err.profile == {"ram_gb": 16.0}
    assert "--override-capacity" in str(err)
    assert "S2-09" in str(err)

    text = cns_device.format_device_profile(
        {
            "hostname": "devbox",
            "platform": "macOS",
            "cpu_cores": 16,
            "ram_gb": 64.0,
            "disk_free_gb": 120.5,
            "gpu": {"available": True, "name": "Apple M4 Max", "vram_gb": None},
            "docker_available": None,
            "max_tier": "unrestricted",
            "detected_at": "2026-12-05T21:00:00Z",
        }
    )
    assert "devbox" in text
    assert "Apple M4 Max" in text
    assert "not probed" in text
    assert "unrestricted" in text


def test_real_detection_corrupt_cache_and_iso_ttl(monkeypatch, tmp_path):
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    home.mkdir()
    (repo / ".eos-local").mkdir(parents=True)
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    # Real hardware detection without mocks (check_docker=False)
    real_prof = cns_device.detect_device_profile(repo, check_docker=False)
    assert real_prof["cpu_cores"] >= 1
    assert real_prof["disk_free_gb"] is not None and real_prof["disk_free_gb"] > 0
    assert real_prof["docker_available"] is None
    assert real_prof["max_tier"] == "unrestricted"
    if sys.platform == "darwin":
        assert real_prof["ram_gb"] is not None and real_prof["ram_gb"] > 0

    # Corrupt global & local JSON falls back safely without crashing
    (home / ".eos").mkdir(parents=True)
    (home / ".eos" / "device_profile.json").write_text("{corrupt", encoding="utf-8")
    (repo / ".eos-local" / "device_profile.json").write_text("[1, 2]", encoding="utf-8")
    fallback = cns_device.load_effective_device_profile(repo, allow_detect=False)
    assert fallback["cpu_cores"] >= 1
    assert fallback["docker_available"] is None
    assert fallback["max_tier"] == "unrestricted"

    # ISO-8601 detected_at fallback (no detected_epoch) is honored for TTL freshness
    from datetime import datetime, timezone

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cns_device.save_device_profile(
        {
            "cpu_cores": 99,
            "docker_available": False,
            "max_tier": "heavy",
            "detected_at": now_iso,
        }
    )
    iso_cached = cns_device.load_effective_device_profile(repo, allow_detect=True)
    assert iso_cached["cpu_cores"] == 99

    # Multiple violations accumulate all reasons
    ok, reasons = cns_device.check_card_capacity(
        {
            "tier": "gpu",
            "min_ram_gb": 128,
            "min_disk_gb": 1000,
            "min_cpu_cores": 64,
            "gpu_required": True,
            "docker_required": True,
        },
        {
            "cpu_cores": 4,
            "ram_gb": 8,
            "disk_free_gb": 10,
            "gpu": {"available": False, "name": None, "vram_gb": None},
            "docker_available": False,
            "max_tier": "light",
        },
    )
    assert not ok
    assert len(reasons) == 6


# ---------------------------------------------------------------------------
# Integration tests: framework/epic.py wiring (S2-03 Part 2)
# ---------------------------------------------------------------------------


def _init_epic_for_device_tests(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str = "dev_repo",
) -> tuple[Path, Path, epic_mod.Epic]:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.delenv("CNS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    epic_mod.clear_path_caches()

    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Device Tester"], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "device@example.com"], check=True, capture_output=True, text=True)

    ep_dir = repo / "specs" / "EPIC_001_DEV"
    epic_mod.init_epic(ep_dir, "EPIC_001_DEV", "Device Capacity Integration Epic", light=True, scope="Device test scope")
    ep = epic_mod.load_epic(ep_dir)
    return home, repo, ep


def _write_card_with_resources(
    ep: epic_mod.Epic,
    card_id: str,
    title: str,
    resources_yaml: str | None = None,
) -> Path:
    epic_mod.new_card(ep, card_id, title, "S1", scope="Test scope.")
    card_path = ep.work / f"{card_id}.md"
    if resources_yaml is not None:
        text = card_path.read_text(encoding="utf-8")
        head, sep, rest = text.partition("\n---\n")
        assert sep == "\n---\n"
        card_path.write_text(f"{head}\n{resources_yaml.rstrip()}\n---\n{rest}", encoding="utf-8")
    return card_path


def test_epic_validate_resources_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _home, repo, ep = _init_epic_for_device_tests(tmp_path, monkeypatch, "val_repo")
    _write_card_with_resources(
        ep,
        "S1-01",
        "Valid resources card",
        (
            "resources:\n"
            "  tier: heavy\n"
            "  min_ram_gb: 16\n"
            "  min_disk_gb: 10.5\n"
            "  min_cpu_cores: 4\n"
            "  gpu_required: false\n"
            "  min_vram_gb: 0\n"
            "  docker_required: true\n"
            "  estimated_minutes: 30"
        ),
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True, text=True)

    capsys.readouterr()
    assert epic_mod.main(["validate", "--epic", str(ep.root)]) == 0
    out = capsys.readouterr().out
    assert "OK:" in out

    # Malformed resources: invalid tier, unknown key, negative number, wrong types
    _write_card_with_resources(
        ep,
        "S1-02",
        "Invalid tier and unknown key",
        "resources:\n  tier: ultra\n  bogus_key: 1\n  min_ram_gb: -4\n  gpu_required: \"yes\"",
    )
    _write_card_with_resources(
        ep,
        "S1-03",
        "Wrong top-level resources type",
        "resources: heavy",
    )

    capsys.readouterr()
    assert epic_mod.main(["validate", "--epic", str(ep.root)]) == 1
    err_out = capsys.readouterr().out
    assert "S1-02.md" in err_out
    assert "resources.tier" in err_out
    assert "unknown key(s)" in err_out
    assert "min_ram_gb" in err_out
    assert "gpu_required" in err_out
    assert "S1-03.md" in err_out
    assert "resources must be a mapping" in err_out


def test_epic_cli_device_detect_and_show(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    home, repo, _ep = _init_epic_for_device_tests(tmp_path, monkeypatch, "cli_dev_repo")
    subprocess_calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        subprocess_calls.append(list(cmd))
        if cmd == ["docker", "info"]:
            return _fake_completed("Server Version: 26.0\n", 0)
        if cmd[:2] == ["sysctl", "-n"] and cmd[2] == "hw.memsize":
            return _fake_completed(str(32 * (1024 ** 3)) + "\n", 0)
        if cmd[0] == "nvidia-smi":
            return _fake_completed("NVIDIA A10, 24576\n", 0)
        return _fake_completed("", 1)

    monkeypatch.setattr(cns_device.subprocess, "run", fake_run)

    # 1. device detect (text)
    capsys.readouterr()
    assert epic_mod.main(["device", "detect", "--repo", str(repo)]) == 0
    text_out = capsys.readouterr().out
    assert "Device Capacity Profile" in text_out
    assert "Saved device profile to" in text_out
    gpath = home / ".cns" / "device_profile.json"
    assert gpath.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(gpath.stat().st_mode) == 0o600
    assert any(c == ["docker", "info"] for c in subprocess_calls)

    # 2. device detect --json
    capsys.readouterr()
    assert epic_mod.main(["device", "detect", "--repo", str(repo), "--json"]) == 0
    detect_json = json.loads(capsys.readouterr().out)
    assert detect_json["docker_available"] is True
    assert detect_json["max_tier"] == "unrestricted"
    assert detect_json["cpu_cores"] >= 1

    # 3. Per-repo override + device show (never invokes docker)
    (repo / ".eos-local").mkdir(parents=True, exist_ok=True)
    (repo / ".eos-local" / "device_profile.json").write_text(
        json.dumps({"max_tier": "standard", "ram_gb": 16.0}),
        encoding="utf-8",
    )
    subprocess_calls.clear()

    capsys.readouterr()
    assert epic_mod.main(["device", "show", "--repo", str(repo)]) == 0
    show_text = capsys.readouterr().out
    assert "max_tier:     standard" in show_text
    assert "local override active" in show_text
    assert all("docker" not in c for c in subprocess_calls)

    capsys.readouterr()
    assert epic_mod.main(["device", "show", "--repo", str(repo), "--json"]) == 0
    show_json = json.loads(capsys.readouterr().out)
    assert show_json["max_tier"] == "standard"
    assert show_json["ram_gb"] == 16.0
    assert all("docker" not in c for c in subprocess_calls)


def test_epic_ready_warning_and_fit_local(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _home, repo, ep = _init_epic_for_device_tests(tmp_path, monkeypatch, "ready_repo")

    # Fast-path check: when no todo card has resources:, ready does not touch device_profile.json
    _write_card_with_resources(ep, "S1-01", "Plain solo card")
    load_calls: list[bool] = []
    orig_load = cns_device.load_effective_device_profile

    def spy_load(repo_root=None, *, allow_detect=False, ttl_seconds=cns_device.DEFAULT_TTL_SECONDS):
        load_calls.append(allow_detect)
        return orig_load(repo_root, allow_detect=allow_detect, ttl_seconds=ttl_seconds)

    monkeypatch.setattr(cns_device, "load_effective_device_profile", spy_load)
    capsys.readouterr()
    assert epic_mod.main(["ready", "--epic", str(ep.root)]) == 0
    plain_out = capsys.readouterr().out
    assert "S1-01\t[- / -]\tPlain solo card" in plain_out
    assert "exceeds local capacity" not in plain_out
    assert load_calls == []

    # Save constrained global profile
    cns_device.save_device_profile(
        {
            "cpu_cores": 4,
            "ram_gb": 16.0,
            "disk_free_gb": 50.0,
            "gpu": {"available": False, "name": None, "vram_gb": None},
            "docker_available": False,
            "max_tier": "standard",
            "detected_epoch": time.time(),
        }
    )

    _write_card_with_resources(ep, "S1-02", "Fits light card", "resources:\n  tier: light\n  min_ram_gb: 8")
    _write_card_with_resources(ep, "S1-03", "Exceeds GPU card", "resources:\n  tier: heavy\n  min_ram_gb: 64\n  gpu_required: true")
    _write_card_with_resources(ep, "S1-04", "Exceeds Docker card", "resources:\n  docker_required: true")

    # Without --fit-local: all 4 cards appear, exceeding cards get warning annotation, profile loaded once with allow_detect=False
    load_calls.clear()
    capsys.readouterr()
    assert epic_mod.main(["ready", "--epic", str(ep.root)]) == 0
    out_all = capsys.readouterr().out
    assert load_calls == [False]
    lines_by_id = {ln.split("\t", 1)[0]: ln for ln in out_all.splitlines() if ln.startswith("S1-")}
    assert set(lines_by_id) == {"S1-01", "S1-02", "S1-03", "S1-04"}
    assert "exceeds local capacity" not in lines_by_id["S1-01"]
    assert "exceeds local capacity" not in lines_by_id["S1-02"]
    assert "[exceeds local capacity:" in lines_by_id["S1-03"]
    assert "[exceeds local capacity:" in lines_by_id["S1-04"]

    # JSON output includes fits_local and capacity_warnings
    load_calls.clear()
    capsys.readouterr()
    assert epic_mod.main(["ready", "--epic", str(ep.root), "--json"]) == 0
    ready_json = json.loads(capsys.readouterr().out)
    assert ready_json["count"] == 4
    by_id = {row["id"]: row for row in ready_json["cards"]}
    assert by_id["S1-01"]["fits_local"] is True and by_id["S1-01"]["capacity_warnings"] == []
    assert by_id["S1-03"]["fits_local"] is False and by_id["S1-03"]["capacity_warnings"]

    # With --fit-local: only S1-01 and S1-02 remain; profile loaded once with allow_detect=False
    load_calls.clear()
    capsys.readouterr()
    assert epic_mod.main(["ready", "--epic", str(ep.root), "--fit-local"]) == 0
    out_fit = capsys.readouterr().out
    assert load_calls == [False]
    assert "S1-01" in out_fit and "S1-02" in out_fit
    assert "S1-03" not in out_fit and "S1-04" not in out_fit

    # Python API ready_cards(..., fit_local=True)
    cards, _ = epic_mod.load_cards(ep)
    fit_ids = [c.id for c in epic_mod.ready_cards(cards, fit_local=True, repo_root=repo)]
    assert fit_ids == ["S1-01", "S1-02"]


def test_claim_card_fast_path_no_resources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _home, _repo, ep = _init_epic_for_device_tests(tmp_path, monkeypatch, "claim_fast_repo")
    _write_card_with_resources(ep, "S1-01", "Standard card without resources")
    _write_card_with_resources(ep, "S1-02", "Card with empty resources mapping", "resources: {}")

    def forbid_load(*args, **kwargs):
        raise AssertionError("load_effective_device_profile must NOT be called when card has no resources:")

    monkeypatch.setattr(cns_device, "load_effective_device_profile", forbid_load)

    epic_mod.claim_card(ep, "S1-01", agent="worker-fast-1")
    epic_mod.claim_card(ep, "S1-02", agent="worker-fast-2")
    assert epic_mod.parse_card(ep.work / "S1-01.md").status == "in_progress"
    assert epic_mod.parse_card(ep.work / "S1-02.md").status == "in_progress"


def test_claim_card_capacity_guard_lock_order_and_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import contextlib

    _home, repo, ep = _init_epic_for_device_tests(tmp_path, monkeypatch, "claim_guard_repo")
    cns_device.save_device_profile(
        {
            "cpu_cores": 8,
            "ram_gb": 16.0,
            "disk_free_gb": 100.0,
            "gpu": {"available": False, "name": None, "vram_gb": None},
            "docker_available": True,
            "max_tier": "unrestricted",
            "detected_epoch": time.time(),
        }
    )

    _write_card_with_resources(
        ep,
        "S1-01",
        "Heavy GPU training card",
        "resources:\n  tier: gpu\n  min_ram_gb: 512\n  gpu_required: true",
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True, text=True)

    # Track epic_lock state to verify load_effective_device_profile ALWAYS runs outside epic_lock
    epic_lock_held = False
    orig_epic_lock = epic_mod.epic_lock
    orig_load = cns_device.load_effective_device_profile
    observed_calls: list[tuple[bool, bool]] = []

    @contextlib.contextmanager
    def tracked_epic_lock(e: epic_mod.Epic):
        nonlocal epic_lock_held
        epic_lock_held = True
        try:
            with orig_epic_lock(e):
                yield
        finally:
            epic_lock_held = False

    def spy_load(repo_root=None, *, allow_detect=False, ttl_seconds=cns_device.DEFAULT_TTL_SECONDS):
        observed_calls.append((epic_lock_held, allow_detect))
        assert not epic_lock_held, "load_effective_device_profile must NEVER run inside epic_lock!"
        assert allow_detect is False
        return orig_load(repo_root, allow_detect=allow_detect, ttl_seconds=ttl_seconds)

    monkeypatch.setattr(epic_mod, "epic_lock", tracked_epic_lock)
    monkeypatch.setattr(cns_device, "load_effective_device_profile", spy_load)

    # 1. Python API refuses with CapacityExceededError and leaves card untouched
    with pytest.raises(cns_device.CapacityExceededError) as exc_info:
        epic_mod.claim_card(ep, "S1-01", agent="worker-1")
    assert exc_info.value.card_id == "S1-01"
    assert "--override-capacity" in str(exc_info.value)
    assert observed_calls == [(False, False)]
    c_before = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c_before.status == "todo" and c_before.opt("agent") is None

    # 2. CLI refuses cleanly (exit 1, clear --override-capacity hint on stderr)
    capsys.readouterr()
    rc = epic_mod.main(["claim", "S1-01", "--epic", str(ep.root), "--agent", "worker-1"])
    assert rc == 1
    cli_err = capsys.readouterr().err
    assert "ERROR:" in cli_err
    assert "--override-capacity" in cli_err

    # 3. CLI with --override-capacity succeeds, logs override in ## History, and preserves valid YAML
    capsys.readouterr()
    rc_ok = epic_mod.main(
        [
            "claim",
            "S1-01",
            "--epic",
            str(ep.root),
            "--agent",
            "worker-1",
            "--override-capacity",
            "--note",
            "Running on remote A100 node",
        ]
    )
    assert rc_ok == 0
    c_after = epic_mod.parse_card(ep.work / "S1-01.md")
    assert c_after.status == "in_progress"
    assert c_after.opt("agent") == "worker-1"
    assert c_after.resources == {"tier": "gpu", "min_ram_gb": 512, "gpu_required": True}
    history_sec = epic_mod.section_text(c_after.body, "History") or ""
    assert "Running on remote A100 node" in history_sec
    assert "[capacity override:" in history_sec

    rep = epic_mod.validate(ep)
    assert rep.ok, rep.errors


