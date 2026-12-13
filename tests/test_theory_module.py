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
    spec = importlib.util.spec_from_file_location("cns_install_theory", ROOT / "scripts" / "install.py")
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
    _run(repo, "cns/epic.py", "init", "--epic", "specs/EPIC_001_THY", "--id", "EPIC_001_THY", "--title", "Theory test")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


E = "specs/EPIC_001_THY"


def _new(repo: Path, cid: str, stage: str, title: str, *extra: str) -> None:
    _run(repo, "cns/epic.py", "new", cid, "--epic", E, "--title", title, "--stage", stage, *extra)


def _add_key(repo: Path, cid: str, line: str) -> None:
    p = repo / E / "_cns" / "work" / f"{cid}.md"
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("\ncreated:", f"\n{line}\ncreated:", 1), encoding="utf-8")


def _validate(repo: Path) -> subprocess.CompletedProcess:
    _run(repo, "cns/epic.py", "render", "--epic", E)
    return _run(repo, "cns/epic.py", "validate", "--epic", E, ok=False)


def _rel(repo: Path, *args: str, ok: bool = True) -> subprocess.CompletedProcess:
    return _run(repo, "cns/modules/theory/relations.py", *args, ok=ok)


# ---------------------------------------------------------------------------
# Off by default: a code-only install is unchanged
# ---------------------------------------------------------------------------


def test_code_only_install_has_no_theory_module_and_unchanged_instructions(tmp_path):
    repo = _repo(tmp_path, "code_only")
    cns_dir = repo / "cns"
    assert not (cns_dir / "modules").exists()
    assert "modules" not in (cns_dir / "cns_repo_config.yaml").read_text(encoding="utf-8")
    # Agent instructions are byte-identical to the shipped core files (no theory rules added).
    assert (cns_dir / "CNS_AGENT_RULES.md").read_bytes() == (ROOT / "instructions" / "CNS_AGENT_RULES.md").read_bytes()
    guide = (ROOT / "instructions" / "AGENTS.example.md").read_bytes().replace(b"framework/", b"cns/")
    assert (repo / "AGENTS.cns.example.md").read_bytes() == guide
    for text in (guide.decode(), (cns_dir / "CNS_AGENT_RULES.md").read_text(encoding="utf-8")):
        low = text.lower()
        for word in ("hypothes", "refut", "supersession", "derives_from", "contradicts"):
            assert word not in low, word
    # Core validation rejects unknown front-matter keys and does not run theory module hooks.
    _new(repo, "S1-A", "S1", "Build feature")
    assert _validate(repo).returncode == 0
    _add_key(repo, "S1-A", "hypothesizes: [S1-B]")
    res = _validate(repo)
    assert res.returncode != 0
    assert "unknown front-matter keys ['hypothesizes']" in res.stdout + res.stderr
    assert "theory:" not in res.stdout + res.stderr


def test_enabling_an_uninstalled_module_is_a_clear_error(tmp_path):
    repo = _repo(tmp_path, "half")
    cfg = repo / "cns" / "cns_repo_config.yaml"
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
    cns_dir = repo / "cns"
    for f in ("THEORY_RULES.md", "relations.py", "hooks.py"):
        assert (cns_dir / "modules" / "theory" / f).read_bytes() == (ROOT / "modules" / "theory" / f).read_bytes()
    assert "modules: [theory]" in (cns_dir / "cns_repo_config.yaml").read_text(encoding="utf-8")
    assert inst.MODULE_POINTERS["theory"] in (repo / "AGENTS.cns.example.md").read_text(encoding="utf-8")

    with pytest.raises(ValueError):
        inst.install(tmp_path / "bad", modules=["nope"])
    assert not (tmp_path / "bad").exists()

    # Opt in later on an existing code-only install: --upgrade --with-module adds files and the flag,
    # keeps every other config line, and a plain --upgrade afterwards refreshes but adds nothing.
    code = _repo(tmp_path, "later")
    cfg = code / "cns" / "cns_repo_config.yaml"
    before = cfg.read_text(encoding="utf-8")
    inst.upgrade(code)
    assert cfg.read_text(encoding="utf-8") == before and not (code / "cns" / "modules").exists()
    res = inst.upgrade(code, modules=["theory"])
    assert "modules/theory/relations.py" in res["updated"]
    after = cfg.read_text(encoding="utf-8")
    assert after.replace("modules: [theory]\n", "") == before
    stale = code / "cns" / "modules" / "theory" / "THEORY_RULES.md"
    stale.write_text("old\n", encoding="utf-8")
    assert "modules/theory/THEORY_RULES.md" in inst.upgrade(code, force=True)["updated"]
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
        p = repo / E / "_cns" / "work" / f"{c}.md"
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
    card = (theory_repo / E / "_cns" / "work" / "S2-CX.md").read_text(encoding="utf-8")
    assert "refutes: [S2-L1]" in card and "refutes S2-L1: n=3 counterexample" in card
    assert _validate(theory_repo).returncode == 0


def test_validation_rejects_forks_cycles_dangling_links_and_circular_support(theory_repo):
    _add_key(theory_repo, "S2-CX", "supersedes: [S2-V1]")  # second superseder of V1: fork
    res = _validate(theory_repo)
    assert res.returncode != 0 and "superseded by 2 items" in res.stdout
    out = json.loads(_rel(theory_repo, "--format", "json", "latest", "S2-V1", "--epic", E).stdout)
    assert out["status"] == "fork" and out["head"] is None
    p = theory_repo / E / "_cns" / "work" / "S2-CX.md"
    p.write_text(p.read_text(encoding="utf-8").replace("supersedes: [S2-V1]\n", ""), encoding="utf-8")
    assert _validate(theory_repo).returncode == 0

    _add_key(theory_repo, "S2-V1", "supersedes: [S2-V3]")  # V3 -> V2 -> V1 -> V3
    assert "supersession cycle" in _validate(theory_repo).stdout
    p = theory_repo / E / "_cns" / "work" / "S2-V1.md"
    p.write_text(p.read_text(encoding="utf-8").replace("supersedes: [S2-V3]\n", ""), encoding="utf-8")

    _add_key(theory_repo, "S2-T1", "supports: [S2-L1]")  # L1 -> L2 -> T1 -> L1
    assert "circular support/derivation" in _validate(theory_repo).stdout
    p = theory_repo / E / "_cns" / "work" / "S2-T1.md"
    p.write_text(p.read_text(encoding="utf-8").replace("supports: [S2-L1]\n", ""), encoding="utf-8")

    _add_key(theory_repo, "S2-T1", "refutes: [S2-NOPE, EPIC_999_ZZZ/S1-X]")
    out = _validate(theory_repo).stdout
    assert "no such item" in out and "epic EPIC_999_ZZZ not found" in out


def test_claims_relations_verdict_dominance_and_knowledge_graph(theory_repo):
    ev = theory_repo / E / "evidence"
    ev.mkdir()
    (ev / "r.md").write_text("# R\n\n## Old bound\n\nx<2\n\n## New bound\n\nx<1\n", encoding="utf-8")
    sys.path.insert(0, str(theory_repo / "cns"))
    try:
        spec = importlib.util.spec_from_file_location("as_thy", theory_repo / "cns" / "audit_state.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        h_old = mod.section_hash(theory_repo / E, {"path": "evidence/r.md", "heading": "Old bound"})
        h_new = mod.section_hash(theory_repo / E, {"path": "evidence/r.md", "heading": "New bound"})
    finally:
        sys.path.remove(str(theory_repo / "cns"))

    def claim(cid, verdict, h, heading, extra=""):
        return (f"- id: {cid}\n  title: {heading}\n  aliases: []\n  verdict: {verdict}\n  resolution: answered\n"
                f"  summary: s\n  reuse: r\n  remaining: m\n  owners: [S2-L1]\n  papers: []\n  depends_on: []\n{extra}"
                f"  refs:\n  - path: evidence/r.md\n    heading: {heading}\n    sha256: {h}\n")

    reg = theory_repo / E / "_cns" / "audit"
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

    _run(theory_repo, "cns/epic.py", "site", "build", "--out", ".eos-site")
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


def _claims_env(repo: Path, names: list[str]):
    """An evidence file with one section per name, and (write, section-hash) helpers for claims.yaml."""
    ev = repo / E / "evidence"
    ev.mkdir(exist_ok=True)
    (ev / "v.md").write_text("# V\n\n" + "".join(f"## {n}\n\nabout {n}\n\n" for n in names), encoding="utf-8")
    sys.path.insert(0, str(repo / "cns"))
    try:
        spec = importlib.util.spec_from_file_location("as_thy_v", repo / "cns" / "audit_state.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        h = {n: mod.section_hash(repo / E, {"path": "evidence/v.md", "heading": n}) for n in names}
    finally:
        sys.path.remove(str(repo / "cns"))
    reg = repo / E / "_cns" / "audit"
    reg.mkdir(parents=True, exist_ok=True)

    def write(*rows: tuple) -> None:
        body = "schema_version: 1\nupdated: '2026-12-04'\nclaims:\n"
        for cid, verdict, *extra in rows:
            body += (f"- id: {cid}\n  title: {cid}\n  aliases: []\n  verdict: {verdict}\n  resolution: answered\n"
                     f"  summary: s\n  reuse: r\n  remaining: m\n  owners: [S2-L1]\n  papers: []\n  depends_on: []\n"
                     + "".join(f"  {line}\n" for line in extra)
                     + f"  refs:\n  - path: evidence/v.md\n    heading: {cid}\n    sha256: {h[cid]}\n")
        (reg / "claims.yaml").write_text(body, encoding="utf-8")

    return write


def test_the_claim_that_holds_a_link_keeps_its_own_verdict_for_every_relation(theory_repo):
    """0.5.2 fixed this for refutes. The same rule holds for supersedes, supports, derives_from and contradicts."""
    K = "claim/EPIC_001_THY/"
    write = _claims_env(theory_repo, ["OLD", "NEW", "H", "R", "R2", "CX", "P", "T", "A", "B"])

    def warns() -> str:
        res = _validate(theory_repo)
        assert res.returncode == 0, res.stdout + res.stderr
        return res.stdout

    def state(cid: str) -> dict:
        return json.loads(_rel(theory_repo, "--format", "json", "show", f"claim:{cid}", "--epic", E).stdout)

    # supersedes, labelled correctly: no verdict warning, the new claim is live, the old one superseded.
    write(("OLD", "superseded"), ("NEW", "established", "supersedes: [OLD]"))
    out = warns()
    assert "verdict superseded but" not in out and "but verdict is" not in out
    assert state("NEW")["state"] == "live" and state("OLD")["state"] == "superseded"

    # supersedes, the newer claim given the old one's verdict (the refuter mistake again): named for what it is.
    write(("OLD", "established"), ("NEW", "superseded", "supersedes: [OLD]"))
    out = warns()
    assert f"{K}NEW: verdict superseded but it supersedes {K}OLD and nothing supersedes it" in out
    assert f"{K}OLD: superseded by {K}NEW but verdict is established" in out

    # refuted with no refuter recorded: the shape of a disproof that was itself labelled refuted and has no link.
    write(("H", "refuted"))
    assert f"{K}H: verdict refuted but no item records that it refutes this claim" in warns()
    write(("H", "refuted"), ("R", "established", "refutes: [H]"))
    assert "verdict refuted but" not in warns()
    write(("H", "refuted"), ("R", "refuted", "refutes: [H]"))  # the only refuter is ignored
    out = warns()
    assert f"{K}R: verdict refuted but it refutes {K}H" in out
    assert f"{K}H: verdict refuted but its only refuter(s) {K}R are marked refuted and do not count" in out

    # a refuter that is itself refuted by a link, and a refuter replaced by a version that drops the refutation.
    write(("H", "open"), ("R", "established", "refutes: [H]"), ("CX", "established", "refutes: [R]"))
    out = warns()
    assert f"{K}H: refuted only by {K}R, each of which is itself refuted" in out
    assert f"{K}R: verdict established but refuted by {K}CX" in out
    write(("H", "open"), ("R", "superseded", "refutes: [H]"), ("R2", "established", "supersedes: [R]"))
    assert f"{K}H: refuted only by superseded item(s) {K}R" in warns()
    write(("H", "refuted"), ("R", "superseded", "refutes: [H]"), ("R2", "established", "supersedes: [R]", "refutes: [H]"))
    assert "refuted only by" not in warns()

    # supports and derives_from: no verdict moves along the link, but the conclusion's verdict must fit its premises.
    write(("P", "open"), ("T", "established", "derives_from: [P]"))
    assert f"{K}T: verdict established but it derives_from {K}P (open)" in warns()
    write(("P", "open"), ("T", "conditional", "derives_from: [P]"))
    assert "but it derives_from" not in warns()
    write(("P", "open"), ("T", "established"), ("A", "open", "supports: [T]"))  # evidence may be weaker than the claim
    assert "but it derives_from" not in warns() and "premise" not in warns()
    write(("P", "refuted"), ("R", "established", "refutes: [P]"), ("T", "established", "derives_from: [P]"),
          ("A", "established", "supports: [P]"))
    out = warns()
    assert f"{K}T: verdict established but it derives_from {K}P, which is refuted" in out
    assert state("T")["state"] == "undermined"
    assert state("A")["state"] == "live"  # supporting a refuted claim does not make the supporter refuted

    # contradicts: live on both sides until one side is refuted or superseded, then on neither.
    write(("A", "established", "contradicts: [B]"), ("B", "established"), ("T", "open", "derives_from: [A]"))
    assert f"contested: {K}A contradicts {K}B" in warns()
    assert state("A")["state"] == "contested" and state("B")["state"] == "contested"
    chain = json.loads(_rel(theory_repo, "--format", "json", "chain", "claim:T", "--epic", E).stdout)
    assert chain["contested"] == [{"key": f"{K}A", "with": [f"{K}B"]}]
    write(("A", "established", "contradicts: [B]"), ("B", "refuted"), ("R", "established", "refutes: [B]"),
          ("T", "open", "derives_from: [A]"))
    assert "contested:" not in warns()
    assert state("A")["state"] == "live"
    sb = state("B")
    assert sb["state"] == "refuted" and "contested" not in sb["flags"]
    con = json.loads(_rel(theory_repo, "--format", "json", "contested", "--epic", E).stdout)
    assert con["contested"] == []
    chain = json.loads(_rel(theory_repo, "--format", "json", "chain", "claim:T", "--epic", E).stdout)
    assert chain["contested"] == []


def test_cards_refuted_only_by_a_refuted_card_are_flagged(theory_repo):
    _new(theory_repo, "S2-CX2", "S2", "Counterexample to the counterexample")
    _rel(theory_repo, "relate", "S2-CX", "refutes", "S2-L1", "--epic", E, "--note", "n=3 counterexample")
    assert "refuted only by" not in _validate(theory_repo).stdout
    _rel(theory_repo, "relate", "S2-CX2", "refutes", "S2-CX", "--epic", E, "--note", "the counterexample is wrong")
    res = _validate(theory_repo)
    assert res.returncode == 0
    assert ("card/EPIC_001_THY/S2-L1: refuted only by card/EPIC_001_THY/S2-CX, each of which is itself refuted"
            in res.stdout)


# ---------------------------------------------------------------------------
# The validator on hand-built graphs (no installation needed)
# ---------------------------------------------------------------------------


def _relations_module():
    name = "cns_theory_relations_src"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "modules" / "theory" / "relations.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def _graph(nodes: dict, edges: list):
    """nodes: {"A": verdict} for claims, {"card:C": None} for cards; edges: [("A", rel, "B")]."""
    rel = _relations_module()
    g = rel.Graph()

    def key(x: str) -> str:
        return f"card/E/{x[5:]}" if x.startswith("card:") else f"claim/E/{x}"

    for x, verdict in nodes.items():
        k = key(x)
        kind = k.split("/")[0]
        g.nodes[k] = rel.Node(k, kind, "E", k.split("/")[2], x, verdict or "done", verdict if kind == "claim" else None)
    g.edges = [rel.Edge(key(a), r, key(b), b) for a, r, b in edges]
    g.build_index()
    _errs, warns = rel.check(g)
    return g, warns


def _about(warns: list, cid: str) -> list:
    return [w for w in warns if w.startswith(f"claim/E/{cid}:") or w.startswith(f"card/E/{cid}:")]


def test_a_disproof_that_was_itself_disproved_is_a_correct_record():
    C = "claim/E/"
    # A (established) refutes B; B (refuted) refutes C. B's refutation is ignored, so C is live: nothing to warn about.
    g, warns = _graph({"A": "established", "B": "refuted", "C": "open"}, [("A", "refutes", "B"), ("B", "refutes", "C")])
    assert warns == []
    assert g.state(C + "C")["state"] == "live"
    assert g.state(C + "B")["flags"]["refuted"] == {"by": [C + "A"], "verdict": True}
    # The refuted item's "by" list names only refuters that count; an ignored one is listed apart.
    g, warns = _graph({"A": "established", "B": "refuted", "C": "refuted"}, [("A", "refutes", "B"), ("B", "refutes", "C")])
    assert g.state(C + "C")["flags"]["refuted"] == {"by": [], "verdict": True, "ignored": [C + "B"]}
    assert g.chain(C + "C")["refutations"] == [{"key": C + "C", "by": [], "verdict": True, "ignored": [C + "B"]}]
    assert [w for w in warns if "its only refuter(s) claim/E/B are marked refuted and do not count" in w] == _about(warns, "C")
    assert _about(warns, "B") == []
    # A disproof given its target's verdict, with nothing refuting it: one warning, and it says which mistake.
    g, warns = _graph({"K": "refuted", "H": "open"}, [("K", "refutes", "H")])
    assert len(_about(warns, "K")) == 1
    assert "verdict refuted but it refutes claim/E/H and nothing refutes it" in _about(warns, "K")[0]
    assert "no item records" not in " ".join(warns)


def test_every_unsettled_mutual_refutation_is_reported():
    _g, warns = _graph({"A": "established", "B": "established", "C": "established"},
                       [("A", "refutes", "B"), ("B", "refutes", "A"), ("A", "refutes", "C"), ("C", "refutes", "A")])
    pairs = [w for w in warns if "refute each other" in w]
    assert len(pairs) == 2 and pairs[0].startswith("claim/E/A and claim/E/B") and pairs[1].startswith("claim/E/A and claim/E/C")


def test_mutual_refutation_is_settled_by_one_refuted_verdict():
    edges = [("A", "refutes", "B"), ("B", "refutes", "A")]
    _g, warns = _graph({"A": "established", "B": "refuted"}, edges)
    assert warns == []
    _g, warns = _graph({"A": "established", "B": "established"}, edges)
    assert any("claim/E/A and claim/E/B refute each other" in w for w in warns)
    assert not any("refuted only by" in w for w in warns)  # reported once, as mutual refutation
    _g, warns = _graph({"A": "refuted", "B": "refuted"}, edges)
    assert any("refute each other" in w for w in warns)
    assert len(_about(warns, "A")) == 1 and "its only refuter(s) claim/E/B are marked refuted" in _about(warns, "A")[0]


def test_an_item_whose_every_refuter_is_refuted_or_superseded_is_flagged():
    live = [("R", "refutes", "H")]
    # one live refuter is enough
    _g, warns = _graph({"H": "refuted", "R": "established", "R1": "established", "X": "established"},
                       live + [("R1", "refutes", "H"), ("X", "refutes", "R1")])
    assert not any("refuted only by" in w for w in warns)
    _g, warns = _graph({"H": "refuted", "R": "established", "R1": "superseded", "R1b": "established"},
                       live + [("R1", "refutes", "H"), ("R1b", "supersedes", "R1")])
    assert not any("refuted only by" in w for w in warns)
    # one refuter superseded by a version that drops the link, the other refuted: nothing live is left
    _g, warns = _graph({"H": "refuted", "R1": "superseded", "R1b": "established", "R2": "established", "X": "established"},
                       [("R1", "refutes", "H"), ("R1b", "supersedes", "R1"), ("R2", "refutes", "H"), ("X", "refutes", "R2")])
    w = _about(warns, "H")
    assert len(w) == 1 and "refuted only by items that are themselves refuted (claim/E/R2) or superseded (claim/E/R1)" in w[0]
    assert "latest version (claim/E/R1b)" in w[0]
    # the latest version restates the refutation but is itself marked refuted, so it does not count
    _g, warns = _graph({"H": "open", "R": "superseded", "R2": "refuted"},
                       [("R", "refutes", "H"), ("R2", "supersedes", "R"), ("R2", "refutes", "H")])
    assert any(w.startswith("claim/E/H: refuted only by superseded item(s) claim/E/R;") for w in warns)
    assert any("claim/E/R2: verdict refuted but it refutes claim/E/H and nothing refutes it" in w for w in warns)
    # restated in a middle version only: the head dropped it
    _g, warns = _graph({"H": "open", "R1": "superseded", "R2": "superseded", "R3": "established"},
                       [("R1", "refutes", "H"), ("R2", "supersedes", "R1"), ("R2", "refutes", "H"), ("R3", "supersedes", "R2")])
    w = _about(warns, "H")
    assert len(w) == 1 and "refuted only by superseded item(s) claim/E/R1, claim/E/R2" in w[0] and "(claim/E/R3)" in w[0]
    # a refuter whose verdict is superseded, with no successor recorded, is stale too
    _g, warns = _graph({"H": "open", "R": "superseded"}, [("R", "refutes", "H")])
    assert any(w.startswith("claim/E/H: refuted only by superseded item(s) claim/E/R;") for w in warns)
    # the latest version already restates the refutation but is itself refuted: nothing is left to restate
    _g, warns = _graph({"H": "open", "R": "superseded", "R2": "established", "Z": "established"},
                       [("R", "refutes", "H"), ("R2", "supersedes", "R"), ("R2", "refutes", "H"), ("Z", "refutes", "R2")])
    (w,) = _about(warns, "H")
    assert w.startswith("claim/E/H: refuted only by items that are themselves refuted (claim/E/R2) or superseded (claim/E/R);")
    assert "restate" not in w
    # restated on the head: covered
    _g, warns = _graph({"H": "refuted", "R1": "superseded", "R2": "established"},
                       [("R1", "refutes", "H"), ("R2", "supersedes", "R1"), ("R2", "refutes", "H")])
    assert warns == []


def test_a_claims_verdict_must_fit_its_premises():
    refuted_p = [("X", "refutes", "P")]
    # a refuted supporter with a live one beside it: the claim still has support, nothing to settle
    _g, warns = _graph({"T": "established", "P": "refuted", "X": "established", "Q": "established"},
                       refuted_p + [("P", "supports", "T"), ("Q", "supports", "T")])
    assert _about(warns, "T") == []
    # every supporter refuted
    _g, warns = _graph({"T": "established", "P": "refuted", "X": "established"}, refuted_p + [("P", "supports", "T")])
    assert any("claim/E/T: verdict established but every premise it has (claim/E/P) is refuted" in w for w in warns)
    # a live derives_from premise beside a refuted supporter: the claim still stands on something
    _g, warns = _graph({"T": "established", "P": "refuted", "X": "established", "Q": "established"},
                       refuted_p + [("P", "supports", "T"), ("T", "derives_from", "Q")])
    assert _about(warns, "T") == []
    # the latest version of a claim is held to the same test, not to a stricter one
    _g, warns = _graph({"T": "established", "T0": "superseded", "P": "refuted", "X": "established", "Q": "established"},
                       refuted_p + [("T", "supersedes", "T0"), ("P", "supports", "T"), ("Q", "supports", "T")])
    assert warns == []
    # a card that is the latest version: flagged when it derives from a refuted item, not for one refuted supporter
    cards = {"card:C": None, "card:C0": None, "P": "refuted", "X": "established", "Q": "established"}
    _g, warns = _graph(cards, refuted_p + [("card:C", "supersedes", "card:C0"), ("P", "supports", "card:C"), ("Q", "supports", "card:C")])
    assert warns == []
    _g, warns = _graph(cards, refuted_p + [("card:C", "supersedes", "card:C0"), ("card:C", "derives_from", "P"), ("Q", "supports", "card:C")])
    assert warns == ["live head card/E/C rests on refuted premise(s) claim/E/P; review"]
    # derived from a refuted premise: flagged whatever else supports it, for conditional claims too
    _g, warns = _graph({"T": "conditional", "P": "refuted", "X": "established", "Q": "established"},
                       refuted_p + [("T", "derives_from", "P"), ("Q", "supports", "T")])
    assert any("claim/E/T: verdict conditional but it derives_from claim/E/P, which is refuted" in w for w in warns)
    # derived from a conditional premise
    _g, warns = _graph({"T": "established", "P": "conditional"}, [("T", "derives_from", "P")])
    assert any("claim/E/T: verdict established but it derives_from claim/E/P (conditional)" in w for w in warns)
    # a premise that is not in the graph does not crash the check
    rel = _relations_module()
    g = rel.Graph()
    g.nodes["claim/E/T"] = rel.Node("claim/E/T", "claim", "E", "T", "T", "established", "established")
    g.edges = [rel.Edge("claim/E/T", "derives_from", "claim/E/GONE", "GONE")]
    g.build_index()
    assert rel.check(g) == ([], [])


def test_an_open_claim_that_refutes_is_flagged():
    g, warns = _graph({"H": "refuted", "R": "open"}, [("R", "refutes", "H")])
    assert _about(warns, "R") == ["claim/E/R: verdict open but it refutes claim/E/H; a claim that refutes is established "
                                  "(or conditional). Until the disproof is settled, record contradicts instead"]
    assert _about(warns, "H") == []  # the refuter still counts; the warning is on the refuter
    _g, warns = _graph({"H": "open", "R": "open"}, [("R", "contradicts", "H")])
    assert _about(warns, "R") == []


def test_a_contradiction_settled_by_supersession_is_not_contested():
    g, warns = _graph({"A": "established", "B": "superseded", "B2": "established"},
                      [("A", "contradicts", "B"), ("B2", "supersedes", "B")])
    assert warns == []
    assert g.state("claim/E/A")["state"] == "live"
    sb = g.state("claim/E/B")
    assert sb["state"] == "superseded" and "contested" not in sb["flags"]
    assert g.contested()["contested"] == []


def test_epics_that_disagree_about_supersession_are_flagged(tmp_path):
    rel = _relations_module()

    def epic(name: str, status: str, supersedes: str = "[]", superseded_by: str = "[]") -> Path:
        root = tmp_path / name
        (root / "_eos").mkdir(parents=True, exist_ok=True)
        (root / "_eos" / "EPIC.md").write_text(
            f"---\nid: {name}\nstatus: {status}\nscope: s\nsupersedes: {supersedes}\nsuperseded_by: {superseded_by}\n"
            "tracked_by: [_eos/STATE.md]\nopen_items: []\n---\n# x\n", encoding="utf-8")
        return root

    # labelled correctly: the newer epic keeps its status, the old one is superseded and names it
    epics = {"EP_A": epic("EP_A", "superseded", superseded_by="[EP_B]"), "EP_B": epic("EP_B", "active", "[EP_A, some-older-plan]")}
    assert rel.check_epics(epics) == []
    # the old epic was never marked
    epics["EP_A"] = epic("EP_A", "active")
    out = rel.check_epics(epics)
    assert len(out) == 1 and out[0].startswith("epic/EP_A/EPIC.md: epic EP_B supersedes this epic, but its status is active")
    # the newer epic given the old one's label
    epics = {"EP_A": epic("EP_A", "active"), "EP_B": epic("EP_B", "superseded", "[EP_A]", "[EP_A]")}
    out = rel.check_epics(epics)
    assert len(out) == 1 and "epic/EP_B/EPIC.md: lists EP_A in both supersedes and superseded_by" in out[0]
    # superseded_by with no matching supersedes on the newer epic
    epics = {"EP_A": epic("EP_A", "superseded", superseded_by="[EP_B]"), "EP_B": epic("EP_B", "active")}
    out = rel.check_epics(epics)
    assert len(out) == 1 and "epic/EP_A/EPIC.md: superseded_by EP_B, but epic/EP_B/EPIC.md does not list EP_A in supersedes" in out[0]
    # each half of the passive label is checked by itself: the status, and the superseded_by entry
    epics = {"EP_A": epic("EP_A", "active", superseded_by="[EP_B]"), "EP_B": epic("EP_B", "active", "[EP_A]")}
    out = rel.check_epics(epics)
    assert len(out) == 1 and "epic EP_B supersedes this epic, but its status is active" in out[0]
    epics = {"EP_A": epic("EP_A", "superseded", superseded_by="[elsewhere]"), "EP_B": epic("EP_B", "active", "[EP_A]")}
    out = rel.check_epics(epics)
    assert out == ["epic/EP_A/EPIC.md: epic EP_B supersedes this epic, but its superseded_by does not name EP_B; "
                   "add EP_B to superseded_by (or remove EP_A from supersedes in epic/EP_B/EPIC.md)"]
    # the newer epic given the old one's status, with nothing superseding it
    epics = {"EP_A": epic("EP_A", "superseded", superseded_by="[EP_B]"), "EP_B": epic("EP_B", "superseded", "[EP_A]")}
    out = rel.check_epics(epics)
    assert len(out) == 1 and out[0].startswith("epic/EP_B/EPIC.md: status superseded but it supersedes EP_A and nothing supersedes it")
    # replaced by an epic kept elsewhere: not checked
    epics["EP_B"] = epic("EP_B", "superseded", "[EP_A]", "[an-epic-in-another-repository]")
    assert rel.check_epics(epics) == []
    # one epic replaced by two
    epics = {"EP_A": epic("EP_A", "superseded", superseded_by="[EP_B, EP_C]"),
             "EP_B": epic("EP_B", "active", "[EP_A]"), "EP_C": epic("EP_C", "active", "[EP_A]")}
    out = rel.check_epics(epics)
    assert out == ["epic/EP_A/EPIC.md: superseded by 2 epics (epic/EP_B/EPIC.md, epic/EP_C/EPIC.md): one epic replaces "
                   "another; make one of them supersede the other"]
    # an epic that names itself
    epics = {"EP_A": epic("EP_A", "active", "[EP_A]")}
    assert rel.check_epics(epics) == ["epic/EP_A/EPIC.md: lists itself in supersedes; remove the entry"]
    # an entry may use the folder name or the id where the EOS name differs
    old = epic("EPIC_001_OLD_long_folder_name", "active")
    epics = {"EPIC_001_OLD": old, "EP_B": epic("EP_B", "active", "[EPIC_001_OLD_long_folder_name]")}
    out = rel.check_epics(epics)
    assert len(out) == 1 and out[0].startswith("epic/EPIC_001_OLD/EPIC.md: epic EP_B supersedes this epic, but its status is active")
    # an epic whose EPIC.md cannot be read is left to the core validator
    (tmp_path / "EP_A" / "_eos" / "EPIC.md").write_bytes(b"---\nid: \xff\xfe\n---\n")
    assert rel.check_epics({"EP_A": tmp_path / "EP_A", "EP_B": epic("EP_B", "active", "[EP_A]")}) == []
    # the check is part of validate: a graph that knows the epics reports it
    g = rel.Graph(epics={"EP_A": epic("EP_A", "active"), "EP_B": epic("EP_B", "active", "[EP_A]")})
    g.build_index()
    _errs, warns = rel.check(g)
    assert len(warns) == 1 and warns[0].startswith("epic/EP_A/EPIC.md: epic EP_B supersedes this epic")


# ---------------------------------------------------------------------------
# Dashboard: the Reasoning tab exists only when the module is on
# ---------------------------------------------------------------------------


def test_code_only_site_has_no_reasoning_section(tmp_path):
    repo = _repo(tmp_path, "code_only_site")
    _new(repo, "S2-A", "S2", "Plain card")
    _run(repo, "cns/epic.py", "site", "build", "--out", ".eos-site")
    snap = json.loads((repo / ".eos-site" / "snapshot.json").read_text(encoding="utf-8"))
    assert "reasoning" not in snap
    html = (repo / ".eos-site" / "index.html").read_text(encoding="utf-8")
    # The static page has no Reasoning tab; app.js injects it only when SNAP.reasoning exists.
    assert 'id="tab-reasoning"' not in html
    app = (repo / "cns" / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert "function syncReasoningTab" in app and "SNAP.reasoning" in app


def test_theory_site_snapshot_has_reasoning_section(theory_repo):
    _new(theory_repo, "S2-CX2", "S2", "Counterexample")
    _add_key(theory_repo, "S2-CX2", "refutes: [S2-L1]")
    _run(theory_repo, "cns/epic.py", "site", "build", "--out", ".eos-site")
    snap = json.loads((theory_repo / ".eos-site" / "snapshot.json").read_text(encoding="utf-8"))
    r = snap["reasoning"]
    assert isinstance(r["warnings"], list)
    app = (theory_repo / "cns" / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert "Relation warnings" in app and "R.warnings" in app  # the tab shows warnings as well as errors
    assert r["counts"]["refuted"] == 1
    assert r["counts"]["live_heads"] == 1 and r["counts"]["errors"] == 0
    head = r["heads"][0]
    assert head["head"] == "card/EPIC_001_THY/S2-V3"
    states = {n["key"]: n["state"] for n in r["nodes"]}
    assert states["card/EPIC_001_THY/S2-L1"] == "refuted"
    assert states["card/EPIC_001_THY/S2-L2"] == "undermined"
    assert states["card/EPIC_001_THY/S2-V1"] == "superseded"
