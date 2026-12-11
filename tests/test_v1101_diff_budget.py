"""Reclaim/dirty diff snapshot budget allocation (recency-first, generated-last, per-file backstop)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_diff  # noqa: E402


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _make_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    for rel, body in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "--allow-empty", "-m", "base")
    return repo


def _touch(repo: Path, rel: str, text: str, mtime: int) -> None:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    os.utime(p, (mtime, mtime))


def _collect(repo: Path, **kw: int) -> dict:
    return eos_diff.collect_card_dirty_diff(
        repo,
        epic_id="EPIC_001_TST",
        card_id="S1-01",
        card_meta={"worktree": str(repo)},
        **kw,
    )


def _paths(res: dict) -> list[str]:
    return [f["path"] for f in res["files"]]


def _body(tag: str, n: int) -> str:
    return "\n".join(f"{tag}_{i} = {i}" for i in range(n)) + "\n"


# ---------------------------------------------------------------------------
# Recency-first ordering
# ---------------------------------------------------------------------------


def test_recent_files_fill_budget_first_and_path_breaks_ties(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {})
    # Newest -> oldest by mtime; "b" and "c" tie and must sort by path.
    _touch(repo, "src/a_old.py", _body("old", 5), 1_000_000)
    _touch(repo, "src/z_new.py", _body("new", 5), 3_000_000)
    _touch(repo, "src/c_tie.py", _body("tie_c", 5), 2_000_000)
    _touch(repo, "src/b_tie.py", _body("tie_b", 5), 2_000_000)
    res = _collect(repo)
    assert _paths(res) == ["src/z_new.py", "src/b_tie.py", "src/c_tie.py", "src/a_old.py"]


def test_most_recent_files_survive_when_line_budget_is_exhausted(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {})
    # 10 files x ~30 lines > 200-line budget; alphabetically-first files are the oldest.
    for idx in range(10):
        _touch(repo, f"src/m_{idx:02d}.py", _body(f"m{idx}", 30), 1_000_000 + idx * 1000)
    res = _collect(repo)
    assert res["truncated"] is True
    assert res["shown_lines"] <= eos_diff.MAX_DIFF_LINES
    shown = _paths(res)
    assert shown[0] == "src/m_09.py"
    assert "src/m_00.py" not in shown
    assert "diff --git a/src/m_09.py" in res["diff_text"]


def test_file_cap_keeps_freshest_not_alphabetical(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {})
    total = eos_diff.MAX_DIFF_FILES + 5
    for idx in range(total):
        _touch(repo, f"f_{idx:02d}.py", "x = 1\n", 1_000_000 + idx)
    res = _collect(repo)
    assert res["total_files"] == total
    shown = set(_paths(res))
    assert f"f_{total - 1:02d}.py" in shown
    assert "f_00.py" not in shown


# ---------------------------------------------------------------------------
# Generated / lock / minified files go last
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rel",
    [
        "package-lock.json",
        "web/yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
        "Cargo.lock",
        "uv.lock",
        "go.sum",
        "Gemfile.lock",
        "composer.lock",
        "static/app.min.js",
        "static/app.min.css",
        "static/app.js.map",
        "dist/bundle.js",
        "pkg/build/out.txt",
        "api/service.pb.go",
        "api/service_pb2.py",
        "api/schema.generated.ts",
        "tests/__snapshots__/x.snap",
        "tests/x.snap",
    ],
)
def test_well_known_generated_patterns(rel: str) -> None:
    assert eos_diff.is_generated_path(rel) is True


@pytest.mark.parametrize("rel", ["src/main.py", "README.md", "lib/build_tools.py", "docs/map.md", "src/lockfile.py"])
def test_regular_source_is_not_generated(rel: str) -> None:
    assert eos_diff.is_generated_path(rel) is False


def test_generated_files_sort_after_older_source_and_source_survives(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {})
    # Generated files are the *newest* on disk and huge, yet must not displace source.
    _touch(repo, "package-lock.json", _body("lock", 400), 9_000_000)
    _touch(repo, "static/app.min.js", _body("min", 400), 9_000_001)
    _touch(repo, "src/old_source.py", _body("src_old", 20), 1_000_000)
    _touch(repo, "src/new_source.py", _body("src_new", 20), 2_000_000)
    res = _collect(repo)
    paths = _paths(res)
    assert paths[:2] == ["src/new_source.py", "src/old_source.py"]
    assert set(paths[2:]) <= {"package-lock.json", "static/app.min.js"}
    by_path = {f["path"]: f for f in res["files"]}
    # Source diffs are intact (no per-file truncation marker, all added lines present).
    for src in ("src/new_source.py", "src/old_source.py"):
        assert not by_path[src].get("file_truncated")
        assert not by_path[src].get("generated")
        assert not any("TRUNCATED" in ln for ln in by_path[src]["diff_lines"])
    assert "src_new_19 = 19" in res["diff_text"]
    assert "src_old_19 = 19" in res["diff_text"]
    for gen in paths[2:]:
        assert by_path[gen]["generated"] is True
    assert len(res["diff_text"].encode("utf-8")) <= eos_diff.MAX_DIFF_BYTES


def test_gitattributes_linguist_generated_hints(tmp_path: Path) -> None:
    attrs = (
        "# comment\n"
        "*.gen.py linguist-generated\n"
        "schema/**  linguist-generated=true\n"
        "/rootonly.txt linguist-generated\n"
        "schema/keep.py -linguist-generated\n"
        "docs/*.md linguist-generated=false\n"
        "other.py text eol=lf\n"
    )
    repo = _make_repo(tmp_path, {".gitattributes": attrs})
    rules = eos_diff.load_generated_attribute_rules(repo)
    assert eos_diff.is_generated_path("a/b/models.gen.py", rules)
    assert eos_diff.is_generated_path("schema/deep/x.py", rules)
    assert eos_diff.is_generated_path("rootonly.txt", rules)
    assert not eos_diff.is_generated_path("sub/rootonly.txt", rules)
    assert not eos_diff.is_generated_path("schema/keep.py", rules)  # later negation wins
    assert not eos_diff.is_generated_path("other.py", rules)
    # Explicit opt-out overrides built-in patterns.
    opt_out = [(eos_diff._gitattr_glob_to_regex("*.lock"), False)]
    assert not eos_diff.is_generated_path("uv.lock", opt_out)

    _touch(repo, "schema/huge.py", _body("huge", 300), 9_000_000)
    _touch(repo, "models.gen.py", _body("gen", 100), 9_000_001)
    _touch(repo, "app/real.py", _body("real", 15), 1_000_000)
    res = _collect(repo)
    paths = _paths(res)
    assert paths[0] == "app/real.py"
    assert set(paths[1:]) <= {"schema/huge.py", "models.gen.py"}
    assert "real_14 = 14" in res["diff_text"]
    by_path = {f["path"]: f for f in res["files"]}
    assert all(by_path[p].get("generated") for p in paths[1:])


def test_gitattributes_parsing_is_safe(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {})
    assert eos_diff.load_generated_attribute_rules(repo) == []
    (repo / ".gitattributes").write_bytes(b"\xff\xfe\x00bad\n[attr]mac x\n\"quoted x\" linguist-generated\n!neg linguist-generated\nsolo\n")
    assert eos_diff.load_generated_attribute_rules(repo) == []
    (repo / ".gitattributes").unlink()
    target = tmp_path / "outside_attrs"
    target.write_text("* linguist-generated\n", encoding="utf-8")
    (repo / ".gitattributes").symlink_to(target)
    assert eos_diff.load_generated_attribute_rules(repo) == []  # symlinks never followed


# ---------------------------------------------------------------------------
# Per-file backstop
# ---------------------------------------------------------------------------


def test_oversized_file_is_capped_with_marker_and_leaves_room(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {"src/giant.py": "BASE = 0\n", "src/small.py": "S = 0\n"})
    _touch(repo, "src/giant.py", "\n".join(f"G_{i} = '{'x' * 60}'" for i in range(1500)) + "\n", 9_000_000)
    _touch(repo, "src/small.py", "S = 0\nNEW_SMALL = 1\n", 1_000_000)
    res = _collect(repo)
    by_path = {f["path"]: f for f in res["files"]}
    giant = by_path["src/giant.py"]
    assert giant["file_truncated"] is True
    assert giant["omitted_lines"] > 1000
    assert giant["omitted_bytes"] > 50_000
    assert "FILE DIFF TRUNCATED" in giant["diff_lines"][-1]
    assert str(giant["omitted_lines"]) in giant["diff_lines"][-1]
    assert str(giant["omitted_bytes"]) in giant["diff_lines"][-1]
    assert len(giant["diff_lines"]) <= eos_diff.MAX_PER_FILE_DIFF_LINES
    # The older small file still gets its (full) diff after the capped giant.
    assert "src/small.py" in by_path
    assert "+NEW_SMALL = 1" in res["diff_text"]
    assert res["truncated"] is True
    assert len(res["diff_text"].encode("utf-8")) <= eos_diff.MAX_DIFF_BYTES
    assert res["shown_lines"] <= eos_diff.MAX_DIFF_LINES


def test_byte_backstop_on_few_very_long_lines(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {"min.txt": "a\n", "tiny.py": "t = 0\n"})
    _touch(repo, "min.txt", "Z" * 60_000 + "\n", 9_000_000)
    _touch(repo, "tiny.py", "t = 1\n", 1_000_000)
    res = _collect(repo)
    by_path = {f["path"]: f for f in res["files"]}
    assert by_path["min.txt"]["file_truncated"] is True
    assert by_path["min.txt"]["omitted_bytes"] > 40_000
    assert "+t = 1" in res["diff_text"]
    assert len(res["diff_text"].encode("utf-8")) <= eos_diff.MAX_DIFF_BYTES


def test_single_file_is_not_clipped_below_total_budget(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {"only.py": "A = 0\n"})
    _touch(repo, "only.py", "\n".join(f"V_{i} = {i}" for i in range(150)) + "\n", 2_000_000)
    res = _collect(repo)
    only = res["files"][0]
    assert not only.get("file_truncated")
    assert "V_149 = 149" in res["diff_text"]


def test_normal_recent_edits_are_not_clipped_by_backstop(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {"a.py": "A = 0\n", "b.py": "B = 0\n"})
    _touch(repo, "a.py", "\n".join(f"A_{i} = {i}" for i in range(80)) + "\n", 2_000_000)
    _touch(repo, "b.py", "\n".join(f"B_{i} = {i}" for i in range(80)) + "\n", 1_000_000)
    res = _collect(repo)
    assert not any(f.get("file_truncated") for f in res["files"])


def test_redaction_survives_capping_and_reordering(tmp_path: Path) -> None:
    secret = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2"
    repo = _make_repo(tmp_path, {"cfg.py": "X = 0\n", "other.py": "O = 0\n", ".env": "K=1\n"})
    lines = [f"filler_{i} = {i}" for i in range(400)]
    lines.insert(2, f'API_KEY = "{secret}"')
    lines.insert(3, "token = 'abcdef123456'")
    _touch(repo, "cfg.py", "\n".join(lines) + "\n", 9_000_000)
    _touch(repo, "other.py", "O = 1\n", 1_000_000)
    _touch(repo, ".env", "SECRET_TOKEN=supersecretvalue123\n", 9_500_000)
    res = _collect(repo)
    blob = res["diff_text"] + "\n".join("\n".join(f["diff_lines"]) for f in res["files"])
    assert secret not in blob
    assert "supersecretvalue123" not in blob
    assert eos_diff.REDACTED_SECRET_MARKER in blob
    assert res["redaction_count"] >= 2
    assert len(res["diff_text"].encode("utf-8")) <= eos_diff.MAX_DIFF_BYTES


def test_reclaim_snapshot_roundtrip_preserves_budget_metadata(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, {"giant.py": "B = 0\n", "yarn.lock": "v1\n", "s.py": "S = 0\n"})
    _touch(repo, "giant.py", "\n".join(f"G_{i} = {i}" for i in range(900)) + "\n", 9_000_000)
    _touch(repo, "yarn.lock", "v2\n", 9_000_001)
    _touch(repo, "s.py", "S = 1\n", 1_000_000)
    res = _collect(repo)
    eos_diff.save_reclaim_diff_snapshot(
        repo, epic_id="EPIC_001_TST", card_id="S1-01", claim_epoch=1, diff_payload=res
    )
    snap = eos_diff.load_reclaim_diff_snapshot(repo, epic_id="EPIC_001_TST", card_id="S1-01", claim_epoch=1)
    assert snap is not None
    by_path = {f["path"]: f for f in snap["files"]}
    assert by_path["giant.py"]["file_truncated"] is True
    assert by_path["yarn.lock"]["generated"] is True
    assert [f["path"] for f in snap["files"]][-1] == "yarn.lock"
    assert len(snap["diff_text"].encode("utf-8")) <= eos_diff.MAX_DIFF_BYTES
