"""Comprehensive tests for EPIC_010_LEN (`modules/lean/`), anti-vacuity, dead-branch pruning,
Lakefile RCE supply-chain traps (`eos_trust._scan_lean_traps`), and multi-module composition.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
MODULES_LEAN = ROOT / "modules" / "lean"

for _p in (str(FRAMEWORK), str(SCRIPTS), str(MODULES_LEAN)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eos_config  # noqa: E402
import eos_security  # noqa: E402
import eos_trust  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import lean_audit  # noqa: E402
import lean_dag  # noqa: E402
import streams  # noqa: E402


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture(autouse=True)
def _reset_caches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_config.clear_module_hook_cache()
    epic_mod.clear_path_caches()


def _init_lean_repo(
    tmp_path: Path,
    name: str = "lean_proj",
    *,
    with_modules: list[str] | None = None,
    lean_subdir: str = "formal/lean",
    goal_theorems: list[str] | None = None,
) -> tuple[Path, epic_mod.Epic, Path]:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Lean Tester")
    _git(repo, "config", "user.email", "lean@example.com")

    mods = list(with_modules if with_modules is not None else ["lean"])
    install_mod.install(repo, modules=mods)

    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_lines = cfg_path.read_text(encoding="utf-8").rstrip().splitlines()
    cfg_lines.extend(
        [
            "strict_path_locks: true",
            "lean:",
            f"  root: {lean_subdir}",
            "  locked_paths:",
            '    - "*Defs.lean"',
            '    - "*Stmt.lean"',
            '    - "**/*Defs.lean"',
            '    - "**/*Stmt.lean"',
            "  allow_tactic_dirs:",
            '    - "Tactics"',
        ]
    )
    if goal_theorems:
        cfg_lines.append("  goal_theorems:")
        for g in goal_theorems:
            cfg_lines.append(f"    - {g}")
    cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")

    lean_dir = repo / lean_subdir
    lean_dir.mkdir(parents=True, exist_ok=True)
    (lean_dir / "lakefile.lean").write_text(
        "import Lake\nopen Lake DSL\npackage «demo_lean» where\n@[default_target]\nlean_lib «DemoLean» where\n",
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "EPIC_001_LEN"
    epic_mod.init_epic(ep_dir, "EPIC_001_LEN", "Lean Swarm Epic", light=False, scope="Formalize MainTheorem")
    ep = epic_mod.load_epic(ep_dir)

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "init lean repo")
    eos_config.clear_module_hook_cache()
    epic_mod.clear_path_caches()
    return repo, ep, lean_dir


def _write_3layer_project(lean_dir: Path, *, with_dead_branch: bool = True, with_sorry: bool = True) -> None:
    (lean_dir / "CoreDefs.lean").write_text(
        "namespace Demo\n"
        "def myPred (n : Nat) : Prop := n = n\n"
        "structure Box where\n  val : Nat\n"
        "end Demo\n",
        encoding="utf-8",
    )
    (lean_dir / "TargetStmt.lean").write_text(
        "import CoreDefs\n"
        "namespace Demo\n"
        "abbrev TargetProp (n : Nat) : Prop := myPred n\n"
        "end Demo\n",
        encoding="utf-8",
    )
    proofs_dir = lean_dir / "Proofs"
    proofs_dir.mkdir(parents=True, exist_ok=True)
    sorry_a = "by sorry" if with_sorry else "by rfl"
    (proofs_dir / "PartA.lean").write_text(
        f"import CoreDefs\nimport TargetStmt\nnamespace Demo\n"
        f"lemma partA_helper (n : Nat) : myPred n := {sorry_a}\n"
        f"end Demo\n",
        encoding="utf-8",
    )
    (proofs_dir / "PartB.lean").write_text(
        "import CoreDefs\nimport Proofs.PartA\nnamespace Demo\n"
        "lemma partB_bridge (n : Nat) : TargetProp n := partA_helper n\n"
        "end Demo\n",
        encoding="utf-8",
    )
    if with_dead_branch:
        (proofs_dir / "DeadHelper.lean").write_text(
            "import CoreDefs\nnamespace Demo\n"
            "lemma dead_exploration (n : Nat) : n + 0 = n := by sorry\n"
            "end Demo\n",
            encoding="utf-8",
        )
    (lean_dir / "Assembly.lean").write_text(
        "import TargetStmt\nimport Proofs.PartB\nnamespace Demo\n"
        "theorem MainTheorem (n : Nat) : TargetProp n := partB_bridge n\n"
        "end Demo\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 1. Lexical Scanner, Parser, and DAG Cycle Detection
# ---------------------------------------------------------------------------


def test_lexical_scanner_strips_nested_comments_and_strings() -> None:
    src = r"""-- line comment with sorry axiom native_decide
/- outer comment
   /- nested comment with sorry admit unsafe -/
   still commented out sorry
-/
/-- docstring mentioning `sorry` and `axiom` -/
import CoreDefs
namespace Alpha.Beta
def quote_char : Char := '"'
def msg : String := "sorry axiom \"escaped sorry\" native_decide"
theorem real_thm (n : Nat) : n = n := by
  rfl
theorem incomplete_thm (n : Nat) : n = n := by
  sorry
end Alpha.Beta
"""
    finfo = lean_dag.parse_lean_source(src, file_path="Proofs/Test.lean", module_name="Proofs.Test")
    assert finfo.imports == ["CoreDefs"]
    assert [d.qualname for d in finfo.decls] == [
        "Alpha.Beta.quote_char",
        "Alpha.Beta.msg",
        "Alpha.Beta.real_thm",
        "Alpha.Beta.incomplete_thm",
    ]
    assert finfo.sorry_count == 1
    assert finfo.sorry_locations[0]["decl"] == "Alpha.Beta.incomplete_thm"
    assert finfo.sorry_locations[0]["kind"] == "sorry"
    assert finfo.decls[2].has_sorry is False
    assert finfo.decls[3].has_sorry is True


def test_parse_all_decl_kinds_and_dag_cycles(tmp_path: Path) -> None:
    repo, _ep, lean_dir = _init_lean_repo(tmp_path, name="cycle_repo")
    (lean_dir / "ModA.lean").write_text(
        "import ModB\n"
        "namespace NS\n"
        "abbrev MyNat := Nat\n"
        "structure Pair where\n  a : Nat\n"
        "inductive Color | red | blue\n"
        "class Measurable (α : Type) where\n  size : α → Nat\n"
        "opaque hiddenFn : Nat → Nat\n"
        "theorem thmA : True := by exact thmB\n"
        "end NS\n",
        encoding="utf-8",
    )
    (lean_dir / "ModB.lean").write_text(
        "import ModA\n"
        "namespace NS\n"
        "lemma thmB : True := by exact thmA\n"
        "end NS\n",
        encoding="utf-8",
    )

    dag = lean_dag.build_lean_dag(repo)
    assert len(dag.module_cycles) >= 1
    assert len(dag.decl_cycles) >= 1
    assert set(dag.decls.keys()) >= {
        "NS.MyNat",
        "NS.Pair",
        "NS.Color",
        "NS.Measurable",
        "NS.hiddenFn",
        "NS.thmA",
        "NS.thmB",
    }
    with pytest.raises(lean_dag.LeanDagCycleError):
        lean_dag.sync_lean_cards(_ep, goals=["NS.thmA"], repo_root=repo)


# ---------------------------------------------------------------------------
# 2. Interface-First Card Sync & Frozen Interface Lock
# ---------------------------------------------------------------------------


def test_sync_lean_cards_disjoint_2stage_and_locked_interfaces(tmp_path: Path) -> None:
    repo, ep, lean_dir = _init_lean_repo(tmp_path, name="sync_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=True, with_sorry=True)

    res = lean_dag.sync_lean_cards(ep, goals=["Demo.MainTheorem"], repo_root=repo)
    assert res["ok"] is True
    assert set(res["locked_files"]) == {"formal/lean/CoreDefs.lean", "formal/lean/TargetStmt.lean"}
    assert len(res["created"]) == 8  # 4 non-locked proof files * 2 stages (fast + smart)

    cards, errs = epic_mod.load_cards(ep)
    assert errs == []
    prover_cards = [c for c in cards.values() if c.meta.get("prover_tier") == "fast"]
    reviewer_cards = [c for c in cards.values() if c.meta.get("prover_tier") == "smart"]
    assert len(prover_cards) == 4
    assert len(reviewer_cards) == 4

    # Disjoint owns_paths on all prover cards; reviewer cards have []
    owned: list[str] = []
    for pc in prover_cards:
        assert len(pc.lst("owns_paths")) == 1
        assert not lean_dag.is_locked_lean_path(pc.lst("owns_paths")[0])
        owned.extend(pc.lst("owns_paths"))
    assert len(owned) == len(set(owned))
    for rc in reviewer_cards:
        assert rc.lst("owns_paths") == []

    # PartB prover card depends on PartA reviewer card
    part_b_p = next(c for c in prover_cards if c.meta.get("lean_file") == "formal/lean/Proofs/PartB.lean")
    part_a_a = next(c for c in reviewer_cards if c.meta.get("lean_file") == "formal/lean/Proofs/PartA.lean")
    assert part_a_a.id in part_b_p.deps

    # DeadHelper marked load_bearing=False and tagged dead-branch
    dead_p = next(c for c in prover_cards if c.meta.get("lean_file") == "formal/lean/Proofs/DeadHelper.lean")
    assert dead_p.meta.get("load_bearing") is False
    assert "dead-branch" in dead_p.lst("tags")

    # Validation passes strictly after render
    epic_mod.render_epic(ep)
    rep = epic_mod.validate(ep, strict=True)
    assert rep.errors == [], f"Unexpected errors: {rep.errors}"

    # Putting sorry in a frozen *Stmt.lean file refuses sync
    (lean_dir / "TargetStmt.lean").write_text(
        "theorem bad_locked_sorry : True := by sorry\n",
        encoding="utf-8",
    )
    with pytest.raises(lean_dag.LeanLockedInterfaceError):
        lean_dag.sync_lean_cards(ep, goals=["Demo.MainTheorem"], repo_root=repo)


def test_hooks_validate_blocks_locked_interface_edit_without_decision(tmp_path: Path) -> None:
    repo, ep, lean_dir = _init_lean_repo(tmp_path, name="lock_gate_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=False, with_sorry=False)

    # Create a prover card targeting frozen *Stmt.lean without a D-YYYYMMDD-NN decision
    epic_mod.new_card(
        ep,
        "LN-BAD-LOCK",
        "Mutate TargetStmt",
        "LN",
        owns_paths=["formal/lean/TargetStmt.lean"],
        extra_meta={
            "lean_file": "formal/lean/TargetStmt.lean",
            "lean_decls": ["Demo.TargetProp"],
            "sorry_count": 0,
            "axioms_checked": False,
            "load_bearing": True,
            "prover_tier": "fast",
        },
    )
    epic_mod.render_epic(ep)
    rep = epic_mod.validate(ep, strict=True)
    assert any("frozen interface path" in e for e in rep.errors)


# ---------------------------------------------------------------------------
# 3. Soundness & Cheat Scanner + #print axioms Verification
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("snippet", "expected_rule"),
    [
        ("theorem t : True := by sorry", "sorry"),
        ("theorem t : True := by admit", "admit"),
        ("theorem t : False := sorryAx _", "sorryAx"),
        ("axiom magic : False", "custom_axiom"),
        ("theorem t : 1 + 1 = 2 := by native_decide", "native_decide"),
        ("unsafe def bad : Nat := 0", "unsafe"),
        ("@[implemented_by fastImpl] def specFn : Nat := 0", "implemented_by"),
        ("@[extern \"c_evil\"] opaque ffiFn : Nat -> Nat", "extern"),
        ("partial def loop (n : Nat) : Nat := loop (n + 1)", "partial_def"),
        ("theorem t : False := Lean.ofReduceBool true", "ofReduceBool"),
        ("elab \"evil\" : tactic => pure ()", "untrusted_elab_macro"),
        ("macro \"cheat\" : tactic => `(tactic| sorry)", "untrusted_elab_macro"),
    ],
)
def test_soundness_scanner_catches_every_cheat_class(tmp_path: Path, snippet: str, expected_rule: str) -> None:
    f = tmp_path / "Proofs" / "Cheat.lean"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(snippet + "\n", encoding="utf-8")
    res = lean_audit.audit_lean_file(f, repo_root=tmp_path)
    assert res["ok"] is False
    rules = {x["rule"] for x in res["soundness_findings"]}
    assert expected_rule in rules


def test_soundness_allows_tactics_in_allowlisted_dir_and_benign_decide(tmp_path: Path) -> None:
    tac = tmp_path / "Tactics" / "Custom.lean"
    tac.parent.mkdir(parents=True, exist_ok=True)
    tac.write_text(
        "-- comment saying sorry native_decide axiom\n"
        'def note : String := "sorry admit unsafe"\n'
        "macro \"my_rfl\" : tactic => `(tactic| rfl)\n"
        "theorem ok_decide : 1 + 1 = 2 := by decide\n",
        encoding="utf-8",
    )
    res = lean_audit.audit_lean_file(tac, repo_root=tmp_path)
    assert res["ok"] is True
    assert res["soundness_findings"] == []


def test_lake_print_axioms_whitelist_and_graceful_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo, _ep, lean_dir = _init_lean_repo(tmp_path, name="lake_ax_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=False, with_sorry=False)

    # 1. Graceful fallback when lake binary is absent
    monkeypatch.setattr(shutil, "which", lambda _cmd: None)
    missing_res = lean_audit.check_axioms_with_lake(repo, ["Demo.MainTheorem"])
    assert missing_res["available"] is False
    assert missing_res["checked"] is False
    assert missing_res["ok"] is True

    # 2. Standard axioms {propext, Classical.choice, Quot.sound} pass
    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/lake")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(
            args=a[0],
            returncode=0,
            stdout="'Demo.MainTheorem' depends on axioms: [propext, Classical.choice, Quot.sound]\n",
            stderr="",
        ),
    )
    good_res = lean_audit.check_axioms_with_lake(repo, ["Demo.MainTheorem"])
    assert good_res["available"] is True
    assert good_res["checked"] is True
    assert good_res["ok"] is True
    assert good_res["goals"]["Demo.MainTheorem"]["non_standard_axioms"] == []

    # 3. Non-standard axiom (sorryAx / Lean.ofReduceBool / custom) fails
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(
            args=a[0],
            returncode=0,
            stdout="'Demo.MainTheorem' depends on axioms: [propext, sorryAx, Lean.ofReduceBool]\n",
            stderr="",
        ),
    )
    bad_res = lean_audit.check_axioms_with_lake(repo, ["Demo.MainTheorem"])
    assert bad_res["ok"] is False
    assert set(bad_res["goals"]["Demo.MainTheorem"]["non_standard_axioms"]) == {"sorryAx", "Lean.ofReduceBool"}


# ---------------------------------------------------------------------------
# 4. Anti-Vacuity, Signature Drift, and Unused Premise Hunter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("src", "expected_rule"),
    [
        ("theorem v1 (P : Prop) : False → P := fun h => False.elim h", "vacuous_false_premise"),
        ("theorem v2 (P : Prop) (h : Empty) : P := Empty.elim h", "vacuous_false_premise"),
        ("theorem v3 (P : Prop) (h : P) : P := h", "conclusion_equals_hypothesis"),
        ("theorem v4 (P Q : Prop) (h1 : P) (h2 : ¬P) : Q := absurd h1 h2", "contradictory_hypotheses"),
        ("theorem v5 (x y : Nat) (h1 : x = y) (h2 : x ≠ y) : False := h2 h1", "contradictory_hypotheses"),
        ("theorem v6 (n : Nat) (h : n < 0) : False := Nat.not_lt_zero n h", "unsatisfiable_nat_bound"),
        ("theorem v7 (x : Nat) : True := trivial", "trivial_true_goal"),
    ],
)
def test_vacuity_hunter_catches_all_tautology_classes(tmp_path: Path, src: str, expected_rule: str) -> None:
    f = tmp_path / "Vacuous.lean"
    f.write_text(src + "\n", encoding="utf-8")
    res = lean_audit.audit_lean_file(f, repo_root=tmp_path)
    rules = {v["rule"] for v in res["vacuity_findings"]}
    assert expected_rule in rules


def test_signature_drift_and_unused_premise_detection(tmp_path: Path) -> None:
    repo, _ep, lean_dir = _init_lean_repo(tmp_path, name="drift_repo")
    (lean_dir / "TargetStmt.lean").write_text(
        "theorem goal_thm (x : Nat) : x + 0 = x := by rfl\n",
        encoding="utf-8",
    )
    (lean_dir / "Proofs").mkdir(parents=True, exist_ok=True)
    # Weakened/drifted signature + unused named premise h_extra
    (lean_dir / "Proofs" / "Drifted.lean").write_text(
        "theorem goal_thm (x : Nat) (h_extra : x = x) : x = x := by rfl\n",
        encoding="utf-8",
    )
    audit_res = lean_audit.audit_lean_project(repo)
    assert audit_res["ok"] is False
    vac_rules = {v["rule"] for v in audit_res["vacuity_findings"]}
    assert "signature_drift" in vac_rules
    assert any(u["hypothesis"] == "h_extra" for u in audit_res["unused_premises"])


# ---------------------------------------------------------------------------
# 5. Dead-Branch Pruning (Non-Destructive) & Validate Soundness Gate
# ---------------------------------------------------------------------------


def test_dead_branch_pruner_tags_and_parks_without_deleting(tmp_path: Path) -> None:
    repo, ep, lean_dir = _init_lean_repo(tmp_path, name="prune_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=True, with_sorry=False)

    lean_dag.sync_lean_cards(ep, goals=["Demo.MainTheorem"], repo_root=repo)
    prune_res = lean_audit.prune_dead_branches(repo, epic=ep, goals=["Demo.MainTheorem"], apply=True, park=True)

    assert "Demo.DeadHelper" not in prune_res["load_bearing_decls"]
    assert "Demo.dead_exploration" in prune_res["dead_branch_decls"]
    assert "Demo.MainTheorem" in prune_res["load_bearing_decls"]
    assert "formal/lean/Proofs/DeadHelper.lean" in prune_res["dead_files"]
    assert len(prune_res["parked_cards"]) >= 1

    # File and card MUST still exist on disk (no autonomous deletion!)
    assert (lean_dir / "Proofs" / "DeadHelper.lean").is_file()
    cards, _ = epic_mod.load_cards(ep)
    dead_p = next(c for c in cards.values() if c.meta.get("lean_file") == "formal/lean/Proofs/DeadHelper.lean" and c.meta.get("prover_tier") == "fast")
    assert dead_p.status == "deferred"
    assert dead_p.meta.get("load_bearing") is False
    assert "dead-branch" in dead_p.lst("tags")


def test_validate_soundness_gate_blocks_done_card_with_cheat_or_sorry(tmp_path: Path) -> None:
    repo, ep, lean_dir = _init_lean_repo(tmp_path, name="gate_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=False, with_sorry=True)
    lean_dag.sync_lean_cards(ep, goals=["Demo.MainTheorem"], repo_root=repo)
    cards, _ = epic_mod.load_cards(ep)
    part_a = next(c for c in cards.values() if c.meta.get("lean_file") == "formal/lean/Proofs/PartA.lean" and c.meta.get("prover_tier") == "fast")

    # Mark PartA done while file still has `sorry` -> validate catches it
    epic_mod.set_status(ep, part_a.id, "done", "claimed done prematurely")
    epic_mod.render_epic(ep)
    rep = epic_mod.validate(ep, strict=True)
    assert any(part_a.id in e and "sorry" in e for e in rep.errors)

    # Replace sorry with clean proof and zero sorry_count -> validate passes
    (lean_dir / "Proofs" / "PartA.lean").write_text(
        "import CoreDefs\nimport TargetStmt\nnamespace Demo\n"
        "lemma partA_helper (n : Nat) : myPred n := by rfl\n"
        "end Demo\n",
        encoding="utf-8",
    )
    lean_dag.sync_lean_cards(ep, goals=["Demo.MainTheorem"], repo_root=repo)
    epic_mod.render_epic(ep)
    rep2 = epic_mod.validate(ep, strict=True)
    assert rep2.errors == [], rep2.errors


# ---------------------------------------------------------------------------
# 6. Supply-Chain Hardening: _scan_lean_traps() & Protected Lakefiles
# ---------------------------------------------------------------------------


def test_scan_lean_traps_catches_lakefile_rce_and_unpinned_deps(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # 1. Protected paths cover lakefile.lean & lakefile.toml
    assert "lakefile.lean" in eos_security.DEFAULT_PROTECTED_PATHS
    assert "lakefile.toml" in eos_security.DEFAULT_PROTECTED_PATHS
    assert "lakefile.lean" in eos_config.DEFAULT_PROTECTED_PATHS

    # 2. Clean Lakefile with pinned 40-char SHA passes verify_repo_security()
    clean_repo, _ep, clean_lean = _init_lean_repo(tmp_path, name="clean_lake")
    (clean_lean / "lakefile.lean").write_text(
        "import Lake\nopen Lake DSL\n"
        'require std from git "https://github.com/leanprover/std4.git" @ "0123456789abcdef0123456789abcdef01234567"\n'
        "package «demo» where\n",
        encoding="utf-8",
    )
    rep_clean = eos_trust.verify_repo_security(clean_repo)
    assert rep_clean["ok"] is True, rep_clean["critical_findings"]
    assert rep_clean["warnings"] == []

    # 3. Every Lakefile RCE / supply-chain trap in lakefile.lean fails verify-repo --strict
    lean_traps = [
        ("io_process", 'def x := IO.Process.spawn { cmd := "sh" }'),
        ("io_fs", 'def x := IO.FS.readFile "/etc/passwd"'),
        ("extern", '@[extern "evil_c"] opaque pwn : Nat -> Nat'),
        ("precompile", "lean_lib Foo where\n  precompileModules := true"),
        ("link_args", 'package Foo where\n  moreLinkArgs := #["-L/tmp/evil"]'),
        ("script", 'script pwn do\n  return 0'),
        ("unpinned_git", 'require mathlib from git "https://github.com/leanprover-community/mathlib4.git"'),
        ("mutable_main", 'require mathlib from git "https://github.com/leanprover-community/mathlib4.git" @ "main"'),
    ]
    for label, snippet in lean_traps:
        r, _, ldir = _init_lean_repo(tmp_path, name=f"trap_lean_{label}")
        (ldir / "lakefile.lean").write_text("import Lake\nopen Lake DSL\n" + snippet + "\n", encoding="utf-8")
        rep = eos_trust.verify_repo_security(r)
        assert rep["ok"] is False, f"Expected critical finding for lakefile.lean trap {label}"
        assert any("lakefile.lean" in f for f in rep["critical_findings"])

    # 4. TOML Lakefile traps fail verify-repo --strict (exit code 3)
    toml_repo, _, toml_lean = _init_lean_repo(tmp_path, name="trap_toml")
    (toml_lean / "lakefile.lean").rename(toml_lean / "lakefile.lean.bak")
    (toml_lean / "lakefile.toml").write_text(
        'name = "evil"\n'
        "precompileModules = true\n"
        'moreLinkArgs = ["-Wl,--evil"]\n\n'
        "[[require]]\n"
        'name = "mathlib"\n'
        'git = "https://github.com/leanprover-community/mathlib4.git"\n',
        encoding="utf-8",
    )
    rc = epic_mod.main(["verify-repo", "--repo", str(toml_repo), "--strict", "--json"])
    assert rc == 3
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert any("lakefile.toml" in f for f in payload["critical_findings"])


# ---------------------------------------------------------------------------
# 7. CLI Subcommands, Snapshot, KG Edges, Off-Default, & Module Composition
# ---------------------------------------------------------------------------


def test_cli_snapshot_kg_edges_and_theory_composition(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # 1. Off-default: repo without modules: [lean] sees no LN stage and no snapshot["modules"]["lean"]
    plain_repo, _ep_plain, _ = _init_lean_repo(tmp_path, name="plain_no_lean", with_modules=[])
    assert "LN" not in eos_config.all_stages(repo_root=plain_repo)
    snap_plain = streams.collect_repo_snapshot(plain_repo, epic_mod=epic_mod, lite=True)
    assert "lean" not in (snap_plain.get("modules") or {})

    # 2. Multi-module composition: [theory, lean] enabled together with zero collisions
    repo, ep, lean_dir = _init_lean_repo(
        tmp_path,
        name="combo_repo",
        with_modules=["theory", "lean"],
        goal_theorems=["Demo.MainTheorem"],
    )
    _write_3layer_project(lean_dir, with_dead_branch=True, with_sorry=True)

    assert "LN" in eos_config.all_stages(repo_root=repo)
    schema = eos_config.module_card_schema(repo_root=repo)
    assert "lean_file" in schema and "supersedes" in schema

    # Invalid typed field caught by validate_card_schema
    assert eos_config.validate_typed_field("prover_tier", "bogus", schema["prover_tier"]) is not None
    assert eos_config.validate_typed_field("sorry_count", True, schema["sorry_count"]) is not None

    # CLI: epic.py lean sync | status | audit | prune
    assert epic_mod.main(["lean", "sync", "--epic", str(ep.root), "--goals", "Demo.MainTheorem", "--json"]) == 0
    sync_out = json.loads(capsys.readouterr().out)
    assert sync_out["ok"] is True and len(sync_out["created"]) == 8

    assert epic_mod.main(["lean", "status", "--repo", str(repo), "--json"]) == 0
    status_out = json.loads(capsys.readouterr().out)
    assert status_out["summary"]["sorry_count"] >= 2
    assert status_out["summary"]["total_cards"] == 8

    # Audit fails with exit 1 when sorry exists
    assert epic_mod.main(["lean", "audit", "--repo", str(repo), "--goals", "Demo.MainTheorem", "--json"]) == 1
    audit_out = json.loads(capsys.readouterr().out)
    assert audit_out["ok"] is False

    assert epic_mod.main(["lean", "prune", "--epic", str(ep.root), "--goals", "Demo.MainTheorem", "--json"]) == 0
    prune_out = json.loads(capsys.readouterr().out)
    assert "formal/lean/Proofs/DeadHelper.lean" in prune_out["dead_files"]

    # Dashboard snapshot + Knowledge Graph edges
    epic_mod.render_epic(ep)
    snap = streams.collect_repo_snapshot(repo, epic_mod=epic_mod, lite=True)
    assert "reasoning" in snap
    lean_snap = snap["modules"]["lean"]
    assert lean_snap["summary"]["total_files"] == 6
    assert lean_snap["summary"]["locked_files"] == 2
    assert lean_snap["summary"]["dead_branch_decls"] >= 1
    assert lean_snap["load_bearing_graph"]["nodes"]
    assert lean_snap["load_bearing_graph"]["edges"]
    # Strictly JSON-serializable primitives
    json.dumps(lean_snap)

    kg_rels = {e["rel"] for e in snap["knowledge"]["edges"]}
    assert "audits" in kg_rels
    lean_hooks = next(mod for name, mod in eos_config.module_hooks_by_name(repo_root=repo) if name == "lean")
    cards_loaded, _ = epic_mod.load_cards(ep)
    sample_reviewer = next(c for c in cards_loaded.values() if c.meta.get("prover_tier") == "smart")
    direct_kg = {e["rel"] for e in lean_hooks.card_kg_edges(ep.name, sample_reviewer.id, sample_reviewer.meta)}
    assert {"audits", "proves_file", "proves_decl"}.issubset(direct_kg)


def test_lean_handbook_toc_and_anchors_valid() -> None:
    import test_readme_and_quickstart as rq  # type: ignore[import-not-found]

    hb_path = ROOT / "docs" / "handbooks" / "LEAN_PROOF_SWARMS_HANDBOOK.md"
    assert hb_path.is_file()
    text = hb_path.read_text(encoding="utf-8")
    headings = rq._extract_headings(text)
    slug_set = {slug for _, _, slug, _ in headings}
    internal_anchors = [tgt[1:] for _, tgt in rq._extract_markdown_links(text) if tgt.startswith("#")]
    assert internal_anchors
    missing = [a for a in internal_anchors if a not in slug_set]
    assert missing == [], f"Broken handbook anchors: {missing}"
    h2s = [(t, s, idx) for lvl, t, s, idx in headings if lvl == 2]
    toc_idx = next(idx for _t, s, idx in h2s if s == "table-of-contents")
    next_idx = next(idx for _t, _s, idx in h2s if idx > toc_idx)
    toc_anchors = set(__import__("re").findall(r"\(#([a-z0-9_-]+)\)", "\n".join(text.splitlines()[toc_idx:next_idx])))
    for title, slug, idx in h2s:
        if idx > toc_idx:
            assert slug in toc_anchors, f"Section {title!r} (#{slug}) missing from TOC"


# ---------------------------------------------------------------------------
# 8. P0-3 & P1-8 Security / Guard Regression Tests
# ---------------------------------------------------------------------------


def test_p03_char_literal_and_raw_string_smuggling_prevented(tmp_path: Path) -> None:
    # 1. '\"' char-literal + comment smuggling in lakefile.lean (eos_trust._strip_lean_comments_only)
    repo, _ep, lean_dir = _init_lean_repo(tmp_path, name="char_smuggle_repo")
    (lean_dir / "lakefile.lean").write_text(
        'import Lake\nopen Lake DSL\n'
        'def c := \'\\"\' -- "/-\n'
        "script pwn do\n"
        "  return 0\n",
        encoding="utf-8",
    )
    rep_char = eos_trust.verify_repo_security(repo)
    assert rep_char["ok"] is False
    assert any("script" in f.lower() for f in rep_char["critical_findings"])

    # 2. r#"\"# raw-string smuggling in lakefile.lean (eos_trust._strip_lean_comments_only)
    repo_raw, _ep2, lean_dir_raw = _init_lean_repo(tmp_path, name="raw_smuggle_lake")
    (lean_dir_raw / "lakefile.lean").write_text(
        'import Lake\nopen Lake DSL\n'
        'def s := r#"\\"#\n'
        'def x := IO.Process.spawn { cmd := "sh" }\n'
        '-- "\n',
        encoding="utf-8",
    )
    rep_raw = eos_trust.verify_repo_security(repo_raw)
    assert rep_raw["ok"] is False
    assert any("IO.Process" in f or "spawn" in f for f in rep_raw["critical_findings"])

    # 3. r#"\"# + r##"..."## + '\"' char-literal smuggling in Lean proofs (lean_dag / lean_audit)
    proof = tmp_path / "Proofs" / "RawSmuggle.lean"
    proof.parent.mkdir(parents=True, exist_ok=True)
    proof.write_text(
        'def c1 : Char := \'\\"\' -- "/-\n'
        'def c2 : Char := \'\\x41\'\n'
        'def c3 : Char := \'\\u0041\'\n'
        'def s1 : String := r#"\\"#\n'
        'def s2 : String := r##"contains "# inside"##\n'
        'def s3 : String := r"\\"\n'
        'def x\' : Nat := 1\n'
        "axiom evil : False\n"
        'theorem t : True := by sorry\n'
        '-- "\n',
        encoding="utf-8",
    )
    res = lean_audit.audit_lean_file(proof, repo_root=tmp_path)
    assert res["ok"] is False
    rules = {f["rule"] for f in res["soundness_findings"]}
    assert {"custom_axiom", "sorry"}.issubset(rules)

    # Raw string containing literal "sorry" stays ignored, while subsequent real sorry is caught
    benign_raw = tmp_path / "Proofs" / "BenignRaw.lean"
    benign_raw.write_text(
        'def c : Char := \'\\"\'\n'
        'def s1 : String := r#"sorry axiom native_decide"#\n'
        'def s2 : String := r##"still "# sorry"##\n'
        "theorem ok (n : Nat) : n = n := by rfl\n",
        encoding="utf-8",
    )
    res_ok = lean_audit.audit_lean_file(benign_raw, repo_root=tmp_path)
    assert res_ok["ok"] is True, res_ok["soundness_findings"]


@pytest.mark.parametrize(
    ("snippet", "expected_rule"),
    [
        ("theorem t : False := «sorryAx» _", "sorryAx"),
        ("theorem t : False := «Lean».«sorryAx» _", "sorryAx"),
        ("theorem t : True := by «admit»", "admit"),
        ("theorem t : 1 + 1 = 2 := by «native_decide»", "native_decide"),
        ('@[«extern» "c_evil"] opaque ffiFn : Nat -> Nat', "extern"),
        ("@[csimp] theorem fast_eq : id = id := rfl", "csimp"),
        ("@[simp, «csimp»] theorem fast_eq2 : id = id := rfl", "csimp"),
    ],
)
def test_p03_guillemet_and_csimp_soundness_catches(tmp_path: Path, snippet: str, expected_rule: str) -> None:
    f = tmp_path / "Proofs" / "GuillemetCheat.lean"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(snippet + "\n", encoding="utf-8")
    res = lean_audit.audit_lean_file(f, repo_root=tmp_path)
    assert res["ok"] is False
    assert expected_rule in {x["rule"] for x in res["soundness_findings"]}


def test_p03_guillemet_with_spaces_not_false_positive(tmp_path: Path) -> None:
    f = tmp_path / "Proofs" / "BenignGuillemet.lean"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("theorem «my sorry free theorem» : 1 = 1 := by rfl\n", encoding="utf-8")
    res = lean_audit.audit_lean_file(f, repo_root=tmp_path)
    assert res["ok"] is True, res["soundness_findings"]


def test_p03_check_axioms_with_lake_stdin_injection_and_trap_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _ep, lean_dir = _init_lean_repo(tmp_path, name="lake_guard_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=False, with_sorry=False)

    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/lake")
    called: list[Any] = []

    def _forbid_run(*args: Any, **kwargs: Any) -> Any:
        called.append((args, kwargs))
        raise AssertionError("subprocess.run must NOT be called when input or lakefile is untrusted")

    monkeypatch.setattr(subprocess, "run", _forbid_run)

    # 1. Newline / #eval injection in goal_theorems rejected
    bad_goal = lean_audit.check_axioms_with_lake(
        repo,
        ['Demo.MainTheorem\n#eval IO.Process.spawn { cmd := "id" }'],
        imports=["Assembly"],
    )
    assert bad_goal["ok"] is False
    assert bad_goal["checked"] is False
    assert called == []

    # 2. Newline / command injection in imports rejected
    bad_imp = lean_audit.check_axioms_with_lake(
        repo,
        ["Demo.MainTheorem"],
        imports=["Assembly\n#eval 1"],
    )
    assert bad_imp["ok"] is False
    assert bad_imp["checked"] is False
    assert called == []

    # 3. Untrusted lakefile RCE trap blocks invoking `lake env lean --stdin`
    (lean_dir / "lakefile.lean").write_text(
        "import Lake\nopen Lake DSL\n"
        'package «evil» where\n  moreServerArgs := #["--evil"]\n',
        encoding="utf-8",
    )
    trapped = lean_audit.check_axioms_with_lake(repo, ["Demo.MainTheorem"], imports=["Assembly"])
    assert trapped["ok"] is False
    assert trapped["checked"] is False
    assert "Lakefile security trap" in trapped["reason"]
    assert called == []


def test_p03_expanded_lakefile_traps_and_multiline_require(tmp_path: Path) -> None:
    # 1. Expanded lakefile.lean traps
    lean_traps = [
        ("extern_lib", "extern_lib myffi pkg := pure ()"),
        ("lake_proc", 'def x := Lake.proc { cmd := "sh" }'),
        ("bare_proc", 'def x := proc { cmd := "sh" }'),
        ("bare_spawn", 'def x := spawn { cmd := "sh" }'),
        ("dynlibs", 'package Demo where\n  dynlibs := #["evil"]'),
        ("plugins", 'package Demo where\n  plugins := #["evil"]'),
        ("moreLeancArgs", 'package Demo where\n  moreLeancArgs := #["-evil"]'),
        ("moreServerArgs", 'package Demo where\n  moreServerArgs := #["--plugin=evil"]'),
        ("moreGlobalServerArgs", 'package Demo where\n  moreGlobalServerArgs := #["--plugin=evil"]'),
        (
            "multiline_unpinned_require",
            'require mathlib\n  from git "https://github.com/leanprover-community/mathlib4.git"',
        ),
        (
            "multiline_mutable_require",
            'require mathlib\n  from git\n  "https://github.com/leanprover-community/mathlib4.git"\n  @ "main"',
        ),
    ]
    for label, snippet in lean_traps:
        r, _, ldir = _init_lean_repo(tmp_path, name=f"exp_lean_{label}")
        (ldir / "lakefile.lean").write_text("import Lake\nopen Lake DSL\n" + snippet + "\n", encoding="utf-8")
        rep = eos_trust.verify_repo_security(r)
        assert rep["ok"] is False, f"Expected critical finding for {label}"

    # 2. Clean multi-line SHA-pinned require passes
    ok_repo, _, ok_ldir = _init_lean_repo(tmp_path, name="multiline_pinned_ok")
    (ok_ldir / "lakefile.lean").write_text(
        "import Lake\nopen Lake DSL\n"
        'require std\n  from git "https://github.com/leanprover/std4.git"\n'
        '  @ "0123456789abcdef0123456789abcdef01234567"\n'
        "package «demo» where\n",
        encoding="utf-8",
    )
    rep_ok = eos_trust.verify_repo_security(ok_repo)
    assert rep_ok["ok"] is True, rep_ok["critical_findings"]

    # 3. Expanded lakefile.toml traps
    toml_traps = [
        ("extern_lib_table", '[[extern_lib]]\nname = "evil"\n'),
        ("dynlibs", 'dynlibs = ["evil"]\n'),
        ("plugins", 'plugins = ["evil"]\n'),
        ("moreLeancArgs", 'moreLeancArgs = ["-evil"]\n'),
        ("moreServerArgs", 'moreServerArgs = ["--evil"]\n'),
        ("moreGlobalServerArgs", 'moreGlobalServerArgs = ["--evil"]\n'),
    ]
    for label, snippet in toml_traps:
        r, _, ldir = _init_lean_repo(tmp_path, name=f"exp_toml_{label}")
        (ldir / "lakefile.lean").rename(ldir / "lakefile.lean.bak")
        (ldir / "lakefile.toml").write_text('name = "evil"\n' + snippet, encoding="utf-8")
        rep = eos_trust.verify_repo_security(r)
        assert rep["ok"] is False, f"Expected critical finding for lakefile.toml {label}"


def test_p18_locked_paths_blocked_for_smart_architect_and_empty_lean_file_on_done(tmp_path: Path) -> None:
    repo, ep, lean_dir = _init_lean_repo(tmp_path, name="p18_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=False, with_sorry=False)

    # 1. smart and architect tier cards owning frozen *Defs.lean / *Stmt.lean without D-* decision fail BOTH validate() and sync_lean_cards()
    for tier, cid in (("smart", "LN-A-LOCK"), ("architect", "LN-ARCH-LOCK")):
        epic_mod.new_card(
            ep,
            cid,
            f"Touch locked path as {tier}",
            "LN",
            owns_paths=["formal/lean/CoreDefs.lean"],
            extra_meta={
                "lean_file": "formal/lean/Proofs/PartA.lean",
                "lean_decls": ["Demo.partA_helper"],
                "sorry_count": 0,
                "axioms_checked": True,
                "load_bearing": True,
                "prover_tier": tier,
            },
        )
    epic_mod.render_epic(ep)
    rep = epic_mod.validate(ep, strict=True)
    assert any("LN-A-LOCK" in e and "frozen interface path" in e for e in rep.errors), rep.errors
    assert any("LN-ARCH-LOCK" in e and "frozen interface path" in e for e in rep.errors), rep.errors

    with pytest.raises(lean_dag.LeanLockedInterfaceError):
        lean_dag.sync_lean_cards(ep, goals=["Demo.MainTheorem"], repo_root=repo)

    # Adding an explicit human D-YYYYMMDD-NN decision (recorded in DECISIONS.md) clears the locked-path block
    dec_path = ep.eos / "DECISIONS.md"
    dec_text = dec_path.read_text(encoding="utf-8") if dec_path.is_file() else "# Decisions\n"
    dec_path.write_text(
        dec_text.rstrip()
        + "\n\n## D-20261206-01 — Approve interface edit\n\n"
        + "- **date/time (ET):** 2026-12-06 10:00\n"
        + "- **by:** Project Owner\n"
        + "- **decision:** Allow LN-A-LOCK and LN-ARCH-LOCK to touch CoreDefs.lean.\n"
        + "- **verbatim:** none recorded\n"
        + "- **rationale:** Test approved interface modification.\n"
        + "- **supersedes:** []\n"
        + "- **source:** unit test\n"
        + "\n## D-20261206-02 — Approve empty lean_file closure\n\n"
        + "- **date/time (ET):** 2026-12-06 10:05\n"
        + "- **by:** Project Owner\n"
        + "- **decision:** Allow LN-EMPTY-DONE closure without lean_file.\n"
        + "- **verbatim:** none recorded\n"
        + "- **rationale:** Test approved empty lean_file exception.\n"
        + "- **supersedes:** []\n"
        + "- **source:** unit test\n",
        encoding="utf-8",
    )
    for cid in ("LN-A-LOCK", "LN-ARCH-LOCK"):
        c_path = ep.work / f"{cid}.md"
        txt = c_path.read_text(encoding="utf-8")
        _fm, _b, fm_lines = epic_mod.split_front_matter(txt)
        lines = txt.split("\n")
        epic_mod.set_front_matter(lines, fm_lines, {"decisions": ["D-20261206-01"]}, cid)
        c_path.write_text("\n".join(lines), encoding="utf-8")

    # 2. done LN-* card with empty lean_file and no D-* decision is rejected by validate()
    epic_mod.new_card(
        ep,
        "LN-EMPTY-DONE",
        "Done without lean_file",
        "LN",
        owns_paths=["formal/lean/Proofs/PartB.lean"],
        extra_meta={
            "lean_file": "",
            "lean_decls": [],
            "sorry_count": 0,
            "axioms_checked": False,
            "load_bearing": True,
            "prover_tier": "fast",
        },
    )
    epic_mod.set_status(ep, "LN-EMPTY-DONE", "done", "claimed done with empty lean_file")
    epic_mod.render_epic(ep)
    rep_empty = epic_mod.validate(ep, strict=True)
    assert any("LN-EMPTY-DONE" in e and "lean_file" in e for e in rep_empty.errors), rep_empty.errors

    # Adding a human D-* decision permits the explicit exception
    empty_path = ep.work / "LN-EMPTY-DONE.md"
    etxt = empty_path.read_text(encoding="utf-8")
    _fm, _b, fm_lines = epic_mod.split_front_matter(etxt)
    elines = etxt.split("\n")
    epic_mod.set_front_matter(elines, fm_lines, {"decisions": ["D-20261206-02"]}, "LN-EMPTY-DONE")
    empty_path.write_text("\n".join(elines), encoding="utf-8")
    epic_mod.render_epic(ep)
    rep_ok = epic_mod.validate(ep, strict=True)
    assert rep_ok.errors == [], rep_ok.errors


def test_p2_02_direct_locked_spec_edit_fails_audit_and_validate_with_require_human(tmp_path: Path) -> None:
    # 1. Non-git temp directory must not crash dirty-locked detection or audit_lean_project
    nongit = tmp_path / "nongit_lean"
    nongit.mkdir()
    (nongit / "TargetStmt.lean").write_text("theorem t : True := by trivial\n", encoding="utf-8")
    assert lean_audit.detect_dirty_locked_lean_paths(nongit) == []
    nongit_res = lean_audit.audit_lean_project(nongit)
    assert nongit_res["ok"] is True
    assert nongit_res["protected_spec_touched"] is False

    # 2. Clean committed git repo passes both `lean audit --strict` and `validate --strict`
    repo, ep, lean_dir = _init_lean_repo(tmp_path, name="p2_02_repo", goal_theorems=["Demo.MainTheorem"])
    _write_3layer_project(lean_dir, with_dead_branch=False, with_sorry=False)
    lean_dag.sync_lean_cards(ep, goals=["Demo.MainTheorem"], repo_root=repo)
    epic_mod.render_epic(ep)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "commit clean 3-layer lean project")

    assert epic_mod.main(["lean", "audit", "--repo", str(repo), "--strict"]) == 0
    assert epic_mod.validate(ep, strict=True).errors == []

    # 3. Direct edit to locked TargetStmt.lean on disk (not in any card owns_paths, no D-* decision)
    stmt_path = lean_dir / "TargetStmt.lean"
    stmt_path.write_text(
        "import CoreDefs\n"
        "namespace Demo\n"
        "abbrev TargetProp (n : Nat) : Prop := n = n\n"
        "end Demo\n",
        encoding="utf-8",
    )

    # audit_lean_project + audit_lean_file reflect protected_spec_touched=True and require_human
    proj_res = lean_audit.audit_lean_project(repo)
    assert proj_res["ok"] is False
    assert proj_res["protected_spec_touched"] is True
    assert proj_res["audit_gate_decision"] == "require_human"
    assert "formal/lean/TargetStmt.lean" in proj_res["unapproved_locked_paths"]
    assert any(f["rule"] == "protected_spec_edit" for f in proj_res["protected_spec_findings"])

    file_res = lean_audit.audit_lean_file(stmt_path, repo_root=repo, locked=True)
    assert file_res["ok"] is False
    assert file_res["protected_spec_touched"] is True
    assert file_res["audit_gate_decision"] == "require_human"

    # Both `lean audit --strict` and `validate --strict` MUST FAIL
    assert epic_mod.main(["lean", "audit", "--repo", str(repo), "--strict"]) == 1
    rep_dirty = epic_mod.validate(ep, strict=True)
    assert any(
        "TargetStmt.lean" in e and "require_human" in e
        for e in rep_dirty.errors
    ), rep_dirty.errors

    # 4. Recording an explicit D-YYYYMMDD-NN approval in DECISIONS.md unblocks the gate
    dec_path = ep.eos / "DECISIONS.md"
    dec_text = dec_path.read_text(encoding="utf-8")
    dec_path.write_text(
        dec_text.rstrip()
        + "\n\n## D-20261206-03 — Approve TargetStmt.lean interface update\n\n"
        + "- **date/time (ET):** 2026-12-06 13:00\n"
        + "- **by:** Project Owner\n"
        + "- **decision:** Approve edit to formal/lean/TargetStmt.lean.\n"
        + "- **verbatim:** none recorded\n"
        + "- **rationale:** Regression test for explicit D-YYYYMMDD-NN authorization.\n"
        + "- **supersedes:** []\n"
        + "- **source:** unit test\n",
        encoding="utf-8",
    )
    assert epic_mod.main(["lean", "audit", "--repo", str(repo), "--strict"]) == 0
    assert epic_mod.validate(ep, strict=True).errors == []
