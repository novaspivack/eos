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
import eos_device


def _fake_completed(stdout: str = "", returncode: int = 0) -> SimpleNamespace:
    return SimpleNamespace(stdout=stdout, stderr="", returncode=returncode)


def test_pure_stdlib_no_psutil(monkeypatch):
    """eos_device works even when psutil is unavailable."""
    monkeypatch.setitem(sys.modules, "psutil", None)
    assert "psutil" not in eos_device.__dict__
    errs = eos_device.validate_card_resources({"tier": "standard", "min_ram_gb": 8})
    assert errs == []


def test_detect_device_profile_without_docker_or_gpu(monkeypatch, tmp_path):
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if cmd[:2] == ["sysctl", "-n"] and cmd[2] == "hw.memsize":
            return _fake_completed(str(32 * (1024 ** 3)) + "\n", 0)
        raise AssertionError(f"unexpected subprocess call: {cmd}")

    monkeypatch.setattr(eos_device.subprocess, "run", fake_run)
    profile = eos_device.detect_device_profile(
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

    monkeypatch.setattr(eos_device.subprocess, "run", fake_run_ok)
    prof_ok = eos_device.detect_device_profile(tmp_path, check_docker=True, check_gpu=False)
    assert prof_ok["docker_available"] is True
    assert seen_timeouts == [1]

    def fake_run_timeout(cmd, **kwargs):
        if cmd == ["docker", "info"]:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=1)
        return _fake_completed("", 1)

    monkeypatch.setattr(eos_device.subprocess, "run", fake_run_timeout)
    prof_timeout = eos_device.detect_device_profile(tmp_path, check_docker=True, check_gpu=False)
    assert prof_timeout["docker_available"] is False


def test_detect_ram_linux_sysconf_and_fallback(monkeypatch):
    monkeypatch.setattr(eos_device.sys, "platform", "linux")
    monkeypatch.setattr(
        eos_device.os,
        "sysconf",
        lambda name: 4096 if name == "SC_PAGE_SIZE" else (4 * 1024 * 1024),
        raising=False,
    )
    assert eos_device._detect_ram_gb() == 16.0

    def broken_sysconf(_name):
        raise ValueError("unsupported")

    monkeypatch.setattr(eos_device.os, "sysconf", broken_sysconf, raising=False)
    assert eos_device._detect_ram_gb() is None


def test_detect_gpu_nvidia_smi_and_apple_silicon(monkeypatch):
    def fake_nvidia(cmd, **kwargs):
        if cmd[0] == "nvidia-smi":
            return _fake_completed("NVIDIA RTX 4090, 24564\n", 0)
        return _fake_completed("", 1)

    monkeypatch.setattr(eos_device.subprocess, "run", fake_nvidia)
    gpu = eos_device._detect_gpu()
    assert gpu["available"] is True
    assert gpu["name"] == "NVIDIA RTX 4090"
    assert gpu["vram_gb"] == round(24564 / 1024.0, 2)

    monkeypatch.setattr(eos_device.sys, "platform", "darwin")

    def fake_apple(cmd, **kwargs):
        if cmd[0] == "nvidia-smi":
            raise FileNotFoundError("nvidia-smi")
        if cmd == ["sysctl", "-n", "machdep.cpu.brand_string"]:
            return _fake_completed("Apple M4 Max\n", 0)
        if cmd == ["system_profiler", "SPDisplaysDataType"]:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=2)
        return _fake_completed("", 1)

    monkeypatch.setattr(eos_device.subprocess, "run", fake_apple)
    apple_gpu = eos_device._detect_gpu()
    assert apple_gpu == {"available": True, "name": "Apple M4 Max", "vram_gb": None}


def test_save_device_profile_permissions_0600(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    target = eos_device.save_device_profile({"cpu_cores": 8, "max_tier": "unrestricted"})
    assert target == tmp_path / ".eos" / "device_profile.json"
    assert target.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert json.loads(target.read_text(encoding="utf-8"))["cpu_cores"] == 8


def test_load_effective_device_profile_cache_hit_and_allow_detect_false(monkeypatch, tmp_path):
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    home.mkdir()
    repo.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    docker_calls: list[list[str]] = []

    def tracking_run(cmd, **kwargs):
        if cmd and cmd[0] == "docker":
            docker_calls.append(list(cmd))
            return _fake_completed("", 0)
        if cmd[:2] == ["sysctl", "-n"] and cmd[2] == "hw.memsize":
            return _fake_completed(str(16 * (1024 ** 3)) + "\n", 0)
        return _fake_completed("", 1)

    monkeypatch.setattr(eos_device.subprocess, "run", tracking_run)

    # 1. No cache + allow_detect=False -> fast stdlib baseline, NO docker probe, NOT saved.
    fast_prof = eos_device.load_effective_device_profile(repo, allow_detect=False)
    assert fast_prof["docker_available"] is None
    assert fast_prof["max_tier"] == "unrestricted"
    assert fast_prof["cpu_cores"] >= 1
    assert docker_calls == []
    assert not (home / ".eos" / "device_profile.json").exists()

    # 2. No cache + allow_detect=True -> detects (with docker) and writes 0o600 cache.
    detected = eos_device.load_effective_device_profile(repo, allow_detect=True)
    assert detected["docker_available"] is True
    assert len(docker_calls) == 1
    assert (home / ".eos" / "device_profile.json").is_file()

    # 3. Valid cache hit -> NEVER invokes docker even when allow_detect=True.
    cached = eos_device.load_effective_device_profile(repo, allow_detect=True)
    assert cached["docker_available"] is True
    assert len(docker_calls) == 1

    # 4. Stale cache + allow_detect=False -> NEVER invokes docker.
    stale_data = dict(cached, detected_epoch=time.time() - 100_000)
    eos_device.save_device_profile(stale_data)
    stale_no_detect = eos_device.load_effective_device_profile(
        repo, allow_detect=False, ttl_seconds=86400
    )
    assert stale_no_detect["docker_available"] is True
    assert len(docker_calls) == 1

    # 5. Stale cache + allow_detect=True -> re-probes docker and refreshes cache.
    refreshed = eos_device.load_effective_device_profile(
        repo, allow_detect=True, ttl_seconds=86400
    )
    assert refreshed["docker_available"] is True
    assert len(docker_calls) == 2


def test_per_repo_local_override_merges_over_global(monkeypatch, tmp_path):
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    home.mkdir()
    (repo / ".eos-local").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    eos_device.save_device_profile(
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

    effective = eos_device.load_effective_device_profile(repo, allow_detect=False)
    assert effective["cpu_cores"] == 16
    assert effective["max_tier"] == "standard"
    assert effective["ram_gb"] == 16.0
    assert effective["docker_available"] is False
    assert effective["gpu"] == {"available": True, "name": "RTX 4090", "vram_gb": 8.0}


def test_validate_card_resources():
    assert eos_device.validate_card_resources(None) == []
    assert eos_device.validate_card_resources({}) == []
    assert eos_device.validate_card_resources(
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

    assert eos_device.validate_card_resources(["bad"]) != []
    assert any("unknown" in e for e in eos_device.validate_card_resources({"bogus": 1}))
    assert any("tier" in e for e in eos_device.validate_card_resources({"tier": "mega"}))
    assert any("min_ram_gb" in e for e in eos_device.validate_card_resources({"min_ram_gb": -1}))
    assert any("min_ram_gb" in e for e in eos_device.validate_card_resources({"min_ram_gb": True}))
    assert any("min_ram_gb" in e for e in eos_device.validate_card_resources({"min_ram_gb": float("nan")}))
    assert any("min_disk_gb" in e for e in eos_device.validate_card_resources({"min_disk_gb": "10"}))
    assert any("min_cpu_cores" in e for e in eos_device.validate_card_resources({"min_cpu_cores": 2.5}))
    assert any("min_cpu_cores" in e for e in eos_device.validate_card_resources({"min_cpu_cores": -2}))
    assert any("gpu_required" in e for e in eos_device.validate_card_resources({"gpu_required": "yes"}))
    assert any("docker_required" in e for e in eos_device.validate_card_resources({"docker_required": 1}))
    assert any("estimated_minutes" in e for e in eos_device.validate_card_resources({"estimated_minutes": -5}))


def test_check_card_capacity_all_constraints_and_solo_default():
    # Fast-path on None / empty
    assert eos_device.check_card_capacity(None, {}) == (True, [])
    assert eos_device.check_card_capacity({}, {"max_tier": "light"}) == (True, [])

    base_profile = {
        "cpu_cores": 8,
        "ram_gb": 16.0,
        "disk_free_gb": 40.0,
        "gpu": {"available": True, "name": "GPU", "vram_gb": 8.0},
        "docker_available": True,
        "max_tier": "unrestricted",
    }

    # Solo max_tier="unrestricted" allows even "gpu" tier cards when hardware suffices
    assert eos_device.check_card_capacity({"tier": "gpu"}, base_profile) == (True, [])

    # Tier cap enforcement
    capped = dict(base_profile, max_tier="standard")
    assert eos_device.check_card_capacity({"tier": "light"}, capped) == (True, [])
    assert eos_device.check_card_capacity({"tier": "standard"}, capped) == (True, [])
    ok, reasons = eos_device.check_card_capacity({"tier": "heavy"}, capped)
    assert not ok and any("max_tier" in r for r in reasons)

    # Numeric constraints
    ok, reasons = eos_device.check_card_capacity({"min_ram_gb": 32}, base_profile)
    assert not ok and any("RAM" in r for r in reasons)

    ok, reasons = eos_device.check_card_capacity({"min_disk_gb": 100}, base_profile)
    assert not ok and any("disk" in r for r in reasons)

    ok, reasons = eos_device.check_card_capacity({"min_cpu_cores": 16}, base_profile)
    assert not ok and any("CPU" in r for r in reasons)

    # GPU and VRAM constraints
    no_gpu = dict(base_profile, gpu={"available": False, "name": None, "vram_gb": None})
    ok, reasons = eos_device.check_card_capacity({"gpu_required": True}, no_gpu)
    assert not ok and any("GPU" in r for r in reasons)

    ok, reasons = eos_device.check_card_capacity({"min_vram_gb": 4}, no_gpu)
    assert not ok and any("VRAM" in r for r in reasons)

    ok, reasons = eos_device.check_card_capacity({"min_vram_gb": 12}, base_profile)
    assert not ok and any("VRAM" in r for r in reasons)
    assert eos_device.check_card_capacity({"min_vram_gb": 8}, base_profile) == (True, [])

    # Unified memory fallback (Apple Silicon vram_gb=None)
    unified = dict(base_profile, ram_gb=32.0, gpu={"available": True, "name": "Apple M4", "vram_gb": None})
    assert eos_device.check_card_capacity({"min_vram_gb": 16}, unified) == (True, [])
    ok, reasons = eos_device.check_card_capacity({"min_vram_gb": 64}, unified)
    assert not ok and any("VRAM" in r for r in reasons)

    # Docker constraint
    no_docker = dict(base_profile, docker_available=False)
    ok, reasons = eos_device.check_card_capacity({"docker_required": True}, no_docker)
    assert not ok and any("Docker" in r for r in reasons)
    unprobed_docker = dict(base_profile, docker_available=None)
    assert eos_device.check_card_capacity({"docker_required": True}, unprobed_docker) == (True, [])


def test_capacity_exceeded_error_and_format():
    err = eos_device.CapacityExceededError(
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

    text = eos_device.format_device_profile(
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
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    # Real hardware detection without mocks (check_docker=False)
    real_prof = eos_device.detect_device_profile(repo, check_docker=False)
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
    fallback = eos_device.load_effective_device_profile(repo, allow_detect=False)
    assert fallback["cpu_cores"] >= 1
    assert fallback["docker_available"] is None
    assert fallback["max_tier"] == "unrestricted"

    # ISO-8601 detected_at fallback (no detected_epoch) is honored for TTL freshness
    from datetime import datetime, timezone

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    eos_device.save_device_profile(
        {
            "cpu_cores": 99,
            "docker_available": False,
            "max_tier": "heavy",
            "detected_at": now_iso,
        }
    )
    iso_cached = eos_device.load_effective_device_profile(repo, allow_detect=True)
    assert iso_cached["cpu_cores"] == 99

    # Multiple violations accumulate all reasons
    ok, reasons = eos_device.check_card_capacity(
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

