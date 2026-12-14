"""Tests for SwarmCNS v2.2.3 `experiments` hardware platform bucketing & `karpathy/autoresearch` parity."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import cns_config  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as installer  # noqa: E402


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _run_py(
    repo: Path, *args: str, ok: bool = True
) -> subprocess.CompletedProcess[str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("PORTABLE_EOS_CONFIG", "EXAMPLE_EOS_CONFIG", "CNS_TRUSTED_RUNTIME")
    }
    res = subprocess.run(
        [sys.executable, *args], cwd=repo, capture_output=True, text=True, env=env
    )
    if ok:
        assert res.returncode == 0, res.stdout + res.stderr
    return res


def _init_exp_repo(tmp_path: Path, name: str = "ar_repo") -> tuple[Path, str, Any]:
    cns_config.clear_module_hook_cache()
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    installer.install(repo, modules=("experiments",))
    ep_rel = "specs/EPIC_001_EXP"
    _run_py(
        repo,
        "cns/epic.py",
        "init",
        "--epic",
        ep_rel,
        "--id",
        "EPIC_001_EXP",
        "--title",
        "AutoResearch Test",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    hooks = dict(cns_config.module_hooks_by_name(repo_root=repo))["experiments"]
    return repo, ep_rel, hooks.experiments


def test_parse_metric_stdout_karpathy_autoresearch_and_formats(tmp_path: Path) -> None:
    _repo, _ep_rel, exp_mod = _init_exp_repo(tmp_path, "parse_repo")

    # 1. Single-line exact karpathy/autoresearch val_bpb format with extra colon padding.
    assert exp_mod._parse_metric_stdout("val_bpb:          0.997900\n", "val_bpb") == pytest.approx(0.9979)

    # 2. Full multi-line karpathy/autoresearch summary block where trailing lines are other stats.
    karpathy_summary = (
        "step 100 | loss 1.1234\n"
        "---\n"
        "val_bpb:          0.997900\n"
        "training_seconds: 300.1\n"
        "total_seconds:    325.9\n"
        "peak_vram_mb:     45060.2\n"
        "mfu_percent:      39.80\n"
        "total_tokens_M:   499.6\n"
        "num_steps:        953\n"
        "num_params_M:     50.3\n"
        "depth:            8\n"
    )
    assert exp_mod._parse_metric_stdout(karpathy_summary, "val_bpb") == pytest.approx(0.9979)

    # 3. Existing metric=value, JSON, and bare numeric formats stay intact.
    assert exp_mod._parse_metric_stdout("val_loss=0.4125\n", "val_loss") == pytest.approx(0.4125)
    assert exp_mod._parse_metric_stdout('{"val_bpb": 0.985}\n', "val_bpb") == pytest.approx(0.985)
    assert exp_mod._parse_metric_stdout("1.024\n", "val_bpb") == pytest.approx(1.024)

    # 4. Non-finite / empty stdout fails loudly.
    with pytest.raises(epic_mod.CnsError):
        exp_mod._parse_metric_stdout("val_bpb:          nan\n", "val_bpb")
    with pytest.raises(epic_mod.CnsError):
        exp_mod._parse_metric_stdout("   \n", "val_bpb")


def test_normalize_platform_validation_and_card_schema(tmp_path: Path) -> None:
    repo, ep_rel, exp_mod = _init_exp_repo(tmp_path, "norm_repo")

    assert exp_mod.normalize_platform(None) is None
    assert exp_mod.normalize_platform("   ") is None
    assert exp_mod.normalize_platform("H100") == "H100"
    assert exp_mod.normalize_platform("A100") == "A100"
    assert exp_mod.normalize_platform("4090") == "4090"
    assert exp_mod.normalize_platform("M4-Max") == "M4-Max"
    assert exp_mod.normalize_platform("M4 Max") == "M4-Max"
    assert exp_mod.normalize_platform("CPU") == "CPU"
    assert exp_mod.normalize_platform("x" * 64) == "x" * 64

    for bad in ("../evil", "H100;rm", "H100\nfoo", "bad/plat", "élan", "x" * 65, True):
        with pytest.raises(epic_mod.CnsError):
            exp_mod.normalize_platform(bad)

    ep = epic_mod.load_epic(repo / ep_rel)
    epic_mod.new_card(
        ep,
        "EXP-01",
        "Valid numeric string platform",
        "EXP",
        scope="Test",
        extra_meta={"platform": "4090", "metric_name": "val_bpb", "metric_direction": "min", "wave": 1},
    )
    epic_mod.render_epic(ep)
    rep_ok = epic_mod.validate(ep, strict=True)
    assert rep_ok.errors == []

    # Invalid platform in card frontmatter fails validate cleanly.
    cpath = ep.work / "EXP-01.md"
    cpath.write_text(
        cpath.read_text(encoding="utf-8").replace('platform: "4090"', 'platform: "../bad"', 1),
        encoding="utf-8",
    )
    rep_bad = epic_mod.validate(ep, strict=True)
    assert any("Invalid platform" in err for err in rep_bad.errors)


def test_evaluate_wave_platform_persists_to_ledger_and_card(tmp_path: Path) -> None:
    repo, ep_rel, exp_mod = _init_exp_repo(tmp_path, "eval_plat_repo")

    eval_script = repo / "prepare.py"
    eval_script.write_text(
        "import sys\n"
        "print('---')\n"
        "print(f'val_bpb:          {sys.argv[1]}')\n"
        "print('training_seconds: 300.0')\n",
        encoding="utf-8",
    )
    eval_sha = hashlib.sha256(eval_script.read_bytes()).hexdigest()
    (repo / "train.py").write_text("DEPTH = 8\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add prepare and train")
    base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

    ep = epic_mod.load_epic(repo / ep_rel)

    # Wave 1: EXP-01 has no card platform -> CLI/evaluate_wave platform="H100" persists to card + ledger.
    epic_mod.new_card(
        ep,
        "EXP-01",
        "H100 candidate",
        "EXP",
        scope="H100 run",
        extra_meta={
            "metric_name": "val_bpb",
            "metric_direction": "min",
            "strategy": "greedy",
            "oracle_type": "benchmark",
            "eval_cmd": "python3 prepare.py 0.997900",
            "eval_script_sha256": eval_sha,
            "editable_paths": ["train.py"],
            "baseline_sha": base_sha,
            "baseline_value": 1.0200,
            "keep_decision": "pending",
            "wave": 1,
        },
    )
    res_h100 = exp_mod.evaluate_wave(ep.root, wave=1, platform="H100")
    assert res_h100["results"][0]["platform"] == "H100"
    assert res_h100["results"][0]["candidate_value"] == pytest.approx(0.9979)
    assert res_h100["results"][0]["keep_decision"] == "keep"

    cards_after, errs = epic_mod.load_cards(ep)
    assert errs == []
    assert cards_after["EXP-01"].meta.get("platform") == "H100"

    # Wave 2: EXP-02 already declares platform="M4-Max" in frontmatter -> preserved even if CLI passes another tag.
    epic_mod.new_card(
        ep,
        "EXP-02",
        "Mac candidate",
        "EXP",
        scope="M4-Max run",
        extra_meta={
            "metric_name": "val_bpb",
            "metric_direction": "min",
            "strategy": "greedy",
            "oracle_type": "benchmark",
            "eval_cmd": "python3 prepare.py 1.015000",
            "eval_script_sha256": eval_sha,
            "editable_paths": ["train.py"],
            "baseline_sha": base_sha,
            "baseline_value": 1.0200,
            "keep_decision": "pending",
            "platform": "M4-Max",
            "wave": 2,
        },
    )
    res_mac = exp_mod.evaluate_wave(ep.root, wave=2, platform="H100")
    assert res_mac["results"][0]["platform"] == "M4-Max"

    # Wave 3 via CLI `--platform 4090` persists onto untagged EXP-03 and ledger.
    epic_mod.new_card(
        ep,
        "EXP-03",
        "RTX 4090 candidate",
        "EXP",
        scope="4090 run",
        extra_meta={
            "metric_name": "val_bpb",
            "metric_direction": "min",
            "strategy": "greedy",
            "oracle_type": "benchmark",
            "eval_cmd": "python3 prepare.py 1.005000",
            "eval_script_sha256": eval_sha,
            "editable_paths": ["train.py"],
            "baseline_sha": base_sha,
            "baseline_value": 1.0200,
            "keep_decision": "pending",
            "wave": 3,
        },
    )
    cli_eval = json.loads(
        _run_py(
            repo,
            "cns/epic.py",
            "exp",
            "evaluate",
            "--wave",
            "3",
            "--epic",
            ep_rel,
            "--platform",
            "4090",
            "--json",
        ).stdout
    )
    assert cli_eval["results"][0]["platform"] == "4090"

    ledger_path = exp_mod.ledger_path_for_epic(ep)
    rows, lerrs = exp_mod.read_ledger(ledger_path)
    assert lerrs == []
    assert [r["platform"] for r in rows] == ["H100", "M4-Max", "4090"]

    epic_mod.render_epic(ep)
    rep = epic_mod.validate(ep, strict=True)
    assert rep.errors == []


def test_leaderboard_platform_filtering_and_compare_mismatch_warning(tmp_path: Path) -> None:
    repo, ep_rel, exp_mod = _init_exp_repo(tmp_path, "lb_cmp_repo")
    ep = epic_mod.load_epic(repo / ep_rel)

    for cid, plat, val, dec in (
        ("EXP-01", "H100", 0.9979, "keep"),
        ("EXP-02", "H100", 1.0042, "discard"),
        ("EXP-03", "M4-Max", 1.0810, "keep"),
        ("EXP-04", None, 1.0500, "discard"),
    ):
        extra: dict[str, Any] = {
            "metric_name": "val_bpb",
            "metric_direction": "min",
            "strategy": "greedy",
            "oracle_type": "benchmark",
            "baseline_value": 1.10,
            "candidate_value": val,
            "keep_decision": dec,
            "wave": 1,
        }
        if plat is not None:
            extra["platform"] = plat
        epic_mod.new_card(ep, cid, f"Run {cid}", "EXP", scope="Bench", extra_meta=extra)

    # 1. Unfiltered leaderboard lists all rows + platforms_present.
    lb_all = exp_mod.leaderboard(repo, epic_path=ep.root)
    assert lb_all["total"] == 4
    assert lb_all["platforms_present"] == ["H100", "M4-Max"]
    assert {e["id"]: e["platform"] for e in lb_all["entries"]} == {
        "EXP-01": "H100",
        "EXP-02": "H100",
        "EXP-03": "M4-Max",
        "EXP-04": None,
    }

    # 2. Platform-filtered leaderboard matches case-insensitively and preserves platforms_present.
    lb_h100 = exp_mod.leaderboard(repo, platform="h100")
    assert lb_h100["platform_filter"] == "h100"
    assert lb_h100["platforms_present"] == ["H100", "M4-Max"]
    assert [e["id"] for e in lb_h100["entries"]] == ["EXP-01", "EXP-02"]

    lb_mac_cli = json.loads(
        _run_py(repo, "cns/epic.py", "exp", "leaderboard", "--epic", ep_rel, "--platform", "m4-max", "--json").stdout
    )
    assert [e["id"] for e in lb_mac_cli["entries"]] == ["EXP-03"]

    # Text CLI output includes platform column and platforms list.
    lb_txt = _run_py(repo, "cns/epic.py", "exp", "leaderboard", "--epic", ep_rel).stdout
    assert "platforms=H100,M4-Max" in lb_txt
    assert "platform=H100" in lb_txt
    assert "platform=M4-Max" in lb_txt

    # 3. compare_experiments: same platform -> platform_mismatch=False, warning=None.
    cmp_same = exp_mod.compare_experiments(ep.root, "EXP-01", "EXP-02")
    assert cmp_same["exp_a"]["platform"] == "H100"
    assert cmp_same["exp_b"]["platform"] == "H100"
    assert cmp_same["platform_mismatch"] is False
    assert cmp_same["warning"] is None
    assert cmp_same["winner"] == "EXP-01"

    # 4. compare_experiments: H100 vs M4-Max -> non-fatal platform_mismatch=True + warning!
    cmp_diff = exp_mod.compare_experiments(ep.root, "EXP-01", "EXP-03")
    assert cmp_diff["exp_a"]["platform"] == "H100"
    assert cmp_diff["exp_b"]["platform"] == "M4-Max"
    assert cmp_diff["platform_mismatch"] is True
    assert cmp_diff["warning"] and "H100" in cmp_diff["warning"] and "M4-Max" in cmp_diff["warning"]

    # 5. compare_experiments: tagged vs untagged -> platform_mismatch=False.
    cmp_untagged = exp_mod.compare_experiments(ep.root, "EXP-01", "EXP-04")
    assert cmp_untagged["platform_mismatch"] is False
    assert cmp_untagged["warning"] is None

    # 6. CLI `exp compare` exits 0 and prints non-fatal WARNING on mismatch.
    cmp_cli_txt = _run_py(repo, "cns/epic.py", "exp", "compare", "EXP-01", "EXP-03", "--epic", ep_rel).stdout
    assert "WARNING:" in cmp_cli_txt
    assert "H100" in cmp_cli_txt and "M4-Max" in cmp_cli_txt
