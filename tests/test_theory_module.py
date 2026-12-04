"""Optional `theory` module: opt-in install, unchanged core when off, relation validation and queries when on."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _installer():
    spec = importlib.util.spec_from_file_location("eos_install_theory", ROOT / "scripts" / "install.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(repo: Path, *args: str, ok: bool = True) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "PORTABLE_EOS_CONFIG"}
    res = subprocess.run([sys.executable, *args], cwd=repo, capture_output=True, text=True, env=env)
    if ok:
        assert res.returncode == 0, res.stdout + res.stderr
    return res


def _repo(tmp_path: Path, name: str, modules=()) -> Path:
    repo = tmp_path / name
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    _installer().install(repo, modules=modules)
    _run(repo, "eos/epic.py", "init", "--epic", "specs/EPIC_001_THY", "--id", "EPIC_001_THY", "--title", "Theory test")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


E = "specs/EPIC_001_THY"


def _new(repo: Path, cid: str, stage: str, title: str, *extra: str) -> None:
    _run(repo, "eos/epic.py", "new", cid, "--epic", E, "--title", title, "--stage", stage, *extra)


def _add_key(repo: Path, cid: str, line: str) -> None:
    p = repo / E / "_eos" / "work" / f"{cid}.md"
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("\ncreated:", f"\n{line}\ncreated:", 1), encoding="utf-8")


def _validate(repo: Path) -> subprocess.CompletedProcess:
    _run(repo, "eos/epic.py", "render", "--epic", E)
    return _run(repo, "eos/epic.py", "validate", "--epic", E, ok=False)


def _rel(repo: Path, *args: str, ok: bool = True) -> subprocess.CompletedProcess:
    return _run(repo, "eos/modules/theory/relations.py", *args, ok=ok)


# ---------------------------------------------------------------------------
# Off by default: a code-only install is unchanged
# ---------------------------------------------------------------------------


def test_code_only_install_has_no_theory_module_and_unchanged_instructions(tmp_path):
    repo = _repo(tmp_path, "code_only")
    eos = repo / "eos"
    assert not (eos / "modules").exists()
    assert "modules" not in (eos / "eos_repo_config.yaml").read_text(encoding="utf-8")
    # Agent instructions are byte-identical to the shipped core files (no theory rules added).
    assert (eos / "EOS_AGENT_RULES.md").read_bytes() == (ROOT / "instructions" / "EOS_AGENT_RULES.md").read_bytes()
    guide = (ROOT / "instructions" / "AGENTS.example.md").read_bytes().replace(b"framework/", b"eos/")
    assert (repo / "AGENTS.eos.example.md").read_bytes() == guide
    for text in (guide.decode(), (eos / "EOS_AGENT_RULES.md").read_text(encoding="utf-8")):
        low = text.lower()
        for word in ("hypothes", "refut", "supersession", "derives_from", "contradicts"):
            assert word not in low, word
    # Core validation is exactly as before: relation keys are unknown keys, so a code repo cannot drift into them.
    _new(repo, "S1-A", "S1", "Build feature")
    assert _validate(repo).returncode == 0
    _add_key(repo, "S1-A", "supersedes: [S1-B]")
    res = _validate(repo)
    assert res.returncode != 0
    assert "unknown front-matter keys ['supersedes']" in res.stdout + res.stderr
    assert "theory:" not in res.stdout + res.stderr


def test_enabling_an_uninstalled_module_is_a_clear_error(tmp_path):
    repo = _repo(tmp_path, "half")
    cfg = repo / "eos" / "eos_repo_config.yaml"
    cfg.write_text(cfg.read_text(encoding="utf-8") + "modules: [theory]\n", encoding="utf-8")
    res = _validate(repo)
    assert res.returncode != 0
    assert "enabled in the repo config but not installed" in res.stdout + res.stderr


# ---------------------------------------------------------------------------
# Installer: rules, tools and flag together
# ---------------------------------------------------------------------------


def test_with_module_installs_rules_tools_and_flag_together(tmp_path):
    inst = _installer()
    repo = _repo(tmp_path, "theory", modules=["theory"])
    eos = repo / "eos"
    for f in ("THEORY_RULES.md", "relations.py", "hooks.py"):
        assert (eos / "modules" / "theory" / f).read_bytes() == (ROOT / "modules" / "theory" / f).read_bytes()
    assert "modules: [theory]" in (eos / "eos_repo_config.yaml").read_text(encoding="utf-8")
    assert "eos/modules/theory/THEORY_RULES.md" in (repo / "AGENTS.eos.example.md").read_text(encoding="utf-8")

    with pytest.raises(ValueError):
        inst.install(tmp_path / "bad", modules=["nope"])
    assert not (tmp_path / "bad").exists()

    # Opt in later on an existing code-only install: --upgrade --with-module adds files and the flag,
    # keeps every other config line, and a plain --upgrade afterwards refreshes but adds nothing.
    code = _repo(tmp_path, "later")
    cfg = code / "eos" / "eos_repo_config.yaml"
    before = cfg.read_text(encoding="utf-8")
    inst.upgrade(code)
    assert cfg.read_text(encoding="utf-8") == before and not (code / "eos" / "modules").exists()
    res = inst.upgrade(code, modules=["theory"])
    assert "modules/theory/relations.py" in res["updated"]
    after = cfg.read_text(encoding="utf-8")
    assert after.replace("modules: [theory]\n", "") == before
    stale = code / "eos" / "modules" / "theory" / "THEORY_RULES.md"
    stale.write_text("old\n", encoding="utf-8")
    assert "modules/theory/THEORY_RULES.md" in inst.upgrade(code)["updated"]
    assert stale.read_bytes() == (ROOT / "modules" / "theory" / "THEORY_RULES.md").read_bytes()
    assert inst.upgrade(code)["updated"] == [] or "modules/theory/THEORY_RULES.md" not in inst.upgrade(code)["updated"]


# ---------------------------------------------------------------------------
# On: validation and queries
# ---------------------------------------------------------------------------


@pytest.fixture()
def theory_repo(tmp_path):
    repo = _repo(tmp_path, "thy", modules=["theory"])
    _new(repo, "IDE-H1", "IDE", "Hypothesis: X follows from Y", "--status", "deferred", "--tags", "hypothesis")
    _new(repo, "S2-L1", "S2", "Lemma 1")
    _new(repo, "S2-L2", "S2", "Lemma 2 from L1")
    _new(repo, "S2-T1", "S2", "Theorem from L2")
    _new(repo, "S2-V1", "S2", "Model v1")
    _new(repo, "S2-V2", "S2", "Model v2")
    _new(repo, "S2-V3", "S2", "Model v3")
    _new(repo, "S2-CX", "S2", "Counterexample to L1")
    _add_key(repo, "S2-L2", "derives_from: [S2-L1]")
    _add_key(repo, "S2-L2", "supports: [S2-T1]")
    _add_key(repo, "S2-V2", "supersedes: [S2-V1]")
    _add_key(repo, "S2-V3", "supersedes: [S2-V2]")
    for c in ("S2-V1", "S2-V2"):
        p = repo / E / "_eos" / "work" / f"{c}.md"
        p.write_text(p.read_text(encoding="utf-8").replace("status: todo", "status: done"), encoding="utf-8")
    return repo


def test_latest_follows_supersession_to_the_head(theory_repo):
    assert _validate(theory_repo).returncode == 0
    out = json.loads(_rel(theory_repo, "--format", "json", "latest", "S2-V1", "--epic", E).stdout)
    assert out["status"] == "ok"
    assert out["head"] == "card/EPIC_001_THY/S2-V3"
    assert out["path"] == ["card/EPIC_001_THY/S2-V1", "card/EPIC_001_THY/S2-V2", "card/EPIC_001_THY/S2-V3"]
    heads = json.loads(_rel(theory_repo, "--format", "json", "heads").stdout)
    assert [h["head"] for h in heads] == ["card/EPIC_001_THY/S2-V3"] and heads[0]["older_versions"] == 2


def test_chain_finds_end_points_and_refutation_along_the_way(theory_repo):
    out = json.loads(_rel(theory_repo, "--format", "json", "chain", "S2-L2", "--epic", E).stdout)
    assert out["upstream"]["ends"] == ["card/EPIC_001_THY/S2-L1"]
    assert out["downstream"]["ends"] == ["card/EPIC_001_THY/S2-T1"]
    assert out["refutations"] == []
    # A counterexample refutes the root premise: the whole chain above it is flagged, never auto-refuted.
    _rel(theory_repo, "relate", "S2-CX", "refutes", "S2-L1", "--epic", E, "--note", "n=3 counterexample")
    out = json.loads(_rel(theory_repo, "--format", "json", "chain", "S2-T1", "--epic", E).stdout)
    assert out["upstream"]["ends"] == ["card/EPIC_001_THY/S2-L1"]
    assert out["refutations"] == [{"key": "card/EPIC_001_THY/S2-L1", "by": ["card/EPIC_001_THY/S2-CX"], "verdict": False}]
    assert out["seed_state"]["state"] == "undermined"
    con = json.loads(_rel(theory_repo, "--format", "json", "contested").stdout)
    assert [r["key"] for r in con["refuted"]] == ["card/EPIC_001_THY/S2-L1"]
    assert {r["key"] for r in con["undermined"]} == {"card/EPIC_001_THY/S2-L2", "card/EPIC_001_THY/S2-T1"}
    card = (theory_repo / E / "_eos" / "work" / "S2-CX.md").read_text(encoding="utf-8")
    assert "refutes: [S2-L1]" in card and "refutes S2-L1: n=3 counterexample" in card
    assert _validate(theory_repo).returncode == 0


def test_validation_rejects_forks_cycles_dangling_links_and_circular_support(theory_repo):
    _add_key(theory_repo, "S2-CX", "supersedes: [S2-V1]")  # second superseder of V1: fork
    res = _validate(theory_repo)
    assert res.returncode != 0 and "superseded by 2 items" in res.stdout
    out = json.loads(_rel(theory_repo, "--format", "json", "latest", "S2-V1", "--epic", E).stdout)
    assert out["status"] == "fork" and out["head"] is None
    p = theory_repo / E / "_eos" / "work" / "S2-CX.md"
    p.write_text(p.read_text(encoding="utf-8").replace("supersedes: [S2-V1]\n", ""), encoding="utf-8")
    assert _validate(theory_repo).returncode == 0

    _add_key(theory_repo, "S2-V1", "supersedes: [S2-V3]")  # V3 -> V2 -> V1 -> V3
    assert "supersession cycle" in _validate(theory_repo).stdout
    p = theory_repo / E / "_eos" / "work" / "S2-V1.md"
    p.write_text(p.read_text(encoding="utf-8").replace("supersedes: [S2-V3]\n", ""), encoding="utf-8")

    _add_key(theory_repo, "S2-T1", "supports: [S2-L1]")  # L1 -> L2 -> T1 -> L1
    assert "circular support/derivation" in _validate(theory_repo).stdout
    p = theory_repo / E / "_eos" / "work" / "S2-T1.md"
    p.write_text(p.read_text(encoding="utf-8").replace("supports: [S2-L1]\n", ""), encoding="utf-8")

    _add_key(theory_repo, "S2-T1", "refutes: [S2-NOPE, EPIC_999_ZZZ/S1-X]")
    out = _validate(theory_repo).stdout
    assert "no such item" in out and "epic EPIC_999_ZZZ not found" in out


def test_claims_relations_verdict_dominance_and_knowledge_graph(theory_repo):
    ev = theory_repo / E / "evidence"
    ev.mkdir()
    (ev / "r.md").write_text("# R\n\n## Old bound\n\nx<2\n\n## New bound\n\nx<1\n", encoding="utf-8")
    sys.path.insert(0, str(theory_repo / "eos"))
    try:
        spec = importlib.util.spec_from_file_location("as_thy", theory_repo / "eos" / "audit_state.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        h_old = mod.section_hash(theory_repo / E, {"path": "evidence/r.md", "heading": "Old bound"})
        h_new = mod.section_hash(theory_repo / E, {"path": "evidence/r.md", "heading": "New bound"})
    finally:
        sys.path.remove(str(theory_repo / "eos"))

    def claim(cid, verdict, h, heading, extra=""):
        return (f"- id: {cid}\n  title: {heading}\n  aliases: []\n  verdict: {verdict}\n  resolution: answered\n"
                f"  summary: s\n  reuse: r\n  remaining: m\n  owners: [S2-L1]\n  papers: []\n  depends_on: []\n{extra}"
                f"  refs:\n  - path: evidence/r.md\n    heading: {heading}\n    sha256: {h}\n")

    reg = theory_repo / E / "_eos" / "audit"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / "claims.yaml").write_text(
        "schema_version: 1\nupdated: '2026-12-03'\nclaims:\n"
        + claim("B-OLD", "established", h_old, "Old bound")
        + claim("B-NEW", "established", h_new, "New bound", "  supersedes: [B-OLD]\n  derives_from: [card:S2-L1]\n"),
        encoding="utf-8")
    res = _validate(theory_repo)
    assert res.returncode == 0
    assert "claim/EPIC_001_THY/B-OLD: superseded by claim/EPIC_001_THY/B-NEW but verdict is established" in res.stdout
    out = json.loads(_rel(theory_repo, "--format", "json", "latest", "claim:B-OLD", "--epic", E).stdout)
    assert out["head"] == "claim/EPIC_001_THY/B-NEW"
    out = json.loads(_rel(theory_repo, "--format", "json", "chain", "claim:B-NEW", "--epic", E).stdout)
    assert out["upstream"]["ends"] == ["card/EPIC_001_THY/S2-L1"]

    _run(theory_repo, "eos/epic.py", "site", "build", "--out", ".eos-site")
    kg = json.loads((theory_repo / ".eos-site" / "snapshot.json").read_text(encoding="utf-8"))["knowledge"]
    rels = {(e["from"], e["rel"], e["to"]) for e in kg["edges"]}
    assert ("claim/EPIC_001_THY/B-NEW", "supersedes", "claim/EPIC_001_THY/B-OLD") in rels
    assert ("claim/EPIC_001_THY/B-NEW", "derives_from", "card/EPIC_001_THY/S2-L1") in rels
    assert ("card/EPIC_001_THY/S2-V3", "supersedes", "card/EPIC_001_THY/S2-V2") in rels

    # A refuting claim is established; one marked refuted is ignored as a refuter and flagged.
    (reg / "claims.yaml").write_text(
        "schema_version: 1\nupdated: '2026-12-03'\nclaims:\n"
        + claim("B-OLD", "refuted", h_old, "Old bound")
        + claim("B-NEW", "refuted", h_new, "New bound", "  refutes: [B-OLD]\n"),
        encoding="utf-8")
    res = _validate(theory_repo)
    assert "claim/EPIC_001_THY/B-NEW: verdict refuted but it refutes claim/EPIC_001_THY/B-OLD" in res.stdout
    (reg / "claims.yaml").write_text(
        "schema_version: 1\nupdated: '2026-12-03'\nclaims:\n"
        + claim("B-OLD", "refuted", h_old, "Old bound")
        + claim("B-NEW", "established", h_new, "New bound", "  refutes: [B-OLD]\n"),
        encoding="utf-8")
    res = _validate(theory_repo)
    assert "verdict refuted but it refutes" not in res.stdout


# ---------------------------------------------------------------------------
# Dashboard: the Reasoning tab exists only when the module is on
# ---------------------------------------------------------------------------


def test_code_only_site_has_no_reasoning_section(tmp_path):
    repo = _repo(tmp_path, "code_only_site")
    _new(repo, "S2-A", "S2", "Plain card")
    _run(repo, "eos/epic.py", "site", "build", "--out", ".eos-site")
    snap = json.loads((repo / ".eos-site" / "snapshot.json").read_text(encoding="utf-8"))
    assert "reasoning" not in snap
    html = (repo / ".eos-site" / "index.html").read_text(encoding="utf-8")
    # The static page has no Reasoning tab; app.js injects it only when SNAP.reasoning exists.
    assert 'id="tab-reasoning"' not in html
    app = (repo / "eos" / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert "function syncReasoningTab" in app and "SNAP.reasoning" in app


def test_theory_site_snapshot_has_reasoning_section(theory_repo):
    _new(theory_repo, "S2-CX2", "S2", "Counterexample")
    _add_key(theory_repo, "S2-CX2", "refutes: [S2-L1]")
    _run(theory_repo, "eos/epic.py", "site", "build", "--out", ".eos-site")
    snap = json.loads((theory_repo / ".eos-site" / "snapshot.json").read_text(encoding="utf-8"))
    r = snap["reasoning"]
    assert r["counts"]["refuted"] == 1
    assert r["counts"]["live_heads"] == 1 and r["counts"]["errors"] == 0
    head = r["heads"][0]
    assert head["head"] == "card/EPIC_001_THY/S2-V3"
    states = {n["key"]: n["state"] for n in r["nodes"]}
    assert states["card/EPIC_001_THY/S2-L1"] == "refuted"
    assert states["card/EPIC_001_THY/S2-L2"] == "undermined"
    assert states["card/EPIC_001_THY/S2-V1"] == "superseded"
