"""Information-architecture, anchor, asset, and parity tests for README.md and QUICKSTART.md."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

from eos_version import EOS_VERSION  # noqa: E402


EXPECTED_DEMO_SCREENSHOTS = (
    "docs/images/eos-cover.png",
    "docs/images/dashboard-overview.png",
    "docs/images/dashboard-overview-light.png",
    "docs/images/dashboard-kanban.png",
    "docs/images/dashboard-epics.png",
    "docs/images/dashboard-dag-latest.png",
    "docs/images/dashboard-dag.png",
    "docs/images/dashboard-knowledge.png",
    "docs/images/dashboard-audit.png",
    "docs/images/dashboard-audit-light.png",
    "docs/images/dashboard-chronology.png",
    "docs/images/dashboard-board.png",
)


def _strip_inline_markdown(text: str) -> str:
    # Convert [label](url) -> label, strip backticks and emphasis markers
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = text.replace("`", "")
    text = re.sub(r"[*_~]+", "", text)
    return text.strip()


def _github_slug(heading_text: str, seen_counts: dict[str, int]) -> str:
    """Compute GitHub-compatible Markdown heading slug (matching github-slugger)."""
    plain = _strip_inline_markdown(heading_text).lower()
    # Keep Unicode word/letter/digit characters, spaces, and hyphens; drop punctuation
    cleaned = "".join(ch for ch in plain if ch.isalnum() or ch in (" ", "-", "_"))
    base = cleaned.replace(" ", "-")
    count = seen_counts.get(base, 0)
    seen_counts[base] = count + 1
    return base if count == 0 else f"{base}-{count}"


def _extract_headings(md_text: str) -> list[tuple[int, str, str, int]]:
    """Return [(level, raw_title, slug, line_index)] ignoring fenced code blocks."""
    headings: list[tuple[int, str, str, int]] = []
    seen_counts: dict[str, int] = {}
    in_fence = False
    for idx, line in enumerate(md_text.splitlines()):
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", line)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            slug = _github_slug(title, seen_counts)
            headings.append((level, title, slug, idx))
    return headings


def _extract_markdown_links(md_text: str) -> list[tuple[str, str]]:
    """Return [(label, target)] outside fenced code blocks and inline code."""
    links: list[tuple[str, str]] = []
    in_fence = False
    for line in md_text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        scrubbed = re.sub(r"`[^`]*`", "", line)
        for label, target in re.findall(r"!?\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", scrubbed):
            links.append((label, target))
    return links


def test_readme_anchors_toc_and_back_to_top() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    lines = readme.splitlines()
    headings = _extract_headings(readme)
    slug_set = {slug for _, _, slug, _ in headings}

    # 1. Every internal #anchor link in README.md must resolve to a real heading slug
    internal_anchors = [
        target[1:]
        for _, target in _extract_markdown_links(readme)
        if target.startswith("#")
    ]
    assert internal_anchors, "Expected internal anchor links in README.md"
    missing = [anchor for anchor in internal_anchors if anchor not in slug_set]
    assert not missing, f"Broken README.md #anchor links: {missing}"

    # 2. Table of Contents exists and links to every major ## section below it
    h2_headings = [(title, slug, idx) for lvl, title, slug, idx in headings if lvl == 2]
    toc_entries = [(title, slug, idx) for title, slug, idx in h2_headings if slug == "table-of-contents"]
    assert len(toc_entries) == 1, "README.md must have exactly one ## Table of Contents"
    toc_idx = toc_entries[0][2]

    major_sections = [(title, slug, idx) for title, slug, idx in h2_headings if idx > toc_idx]
    assert len(major_sections) >= 10, "Expected all major README.md sections below TOC"

    next_h2_after_toc = major_sections[0][2]
    toc_block = "\n".join(lines[toc_idx:next_h2_after_toc])
    toc_anchors = set(re.findall(r"\(#([a-z0-9_-]+)\)", toc_block))

    for title, slug, _ in major_sections:
        assert slug in toc_anchors, f"Section '## {title}' (#{slug}) missing from ## Table of Contents"

    # 3. Every major ## section below TOC ends with [↑ Back to Top](#table-of-contents)
    for pos, (title, _slug, start_idx) in enumerate(major_sections):
        end_idx = major_sections[pos + 1][2] if pos + 1 < len(major_sections) else len(lines)
        section_tail = "\n".join(lines[start_idx:end_idx]).rstrip()
        # Strip trailing --- divider if present
        section_body_lines = [ln for ln in section_tail.splitlines() if ln.strip() != "---"]
        last_non_empty = next((ln.strip() for ln in reversed(section_body_lines) if ln.strip()), "")
        assert last_non_empty == "[↑ Back to Top](#table-of-contents)", (
            f"Section '## {title}' must end with '[↑ Back to Top](#table-of-contents)', got: {last_non_empty!r}"
        )


def test_readme_and_quickstart_relative_links_and_assets_exist() -> None:
    for doc_name in ("README.md", "QUICKSTART.md"):
        text = (ROOT / doc_name).read_text(encoding="utf-8")
        for _label, target in _extract_markdown_links(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            rel_path = target.split("#", 1)[0]
            assert (ROOT / rel_path).exists(), f"{doc_name} references missing path: {rel_path}"

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for img_rel in EXPECTED_DEMO_SCREENSHOTS:
        assert img_rel in readme, f"README.md missing required screenshot {img_rel}"
        assert (ROOT / img_rel).is_file(), f"Missing image file on disk: {img_rel}"


def test_readme_formal_section_branding_and_credits() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    # Zero Meridian references, Demo Project used for showcase
    assert "meridian" not in readme.lower(), "README.md must not mention Meridian"
    assert "Demo Project" in readme

    # Capital-M Metaswarm in prose (outside code blocks/inline code/filenames)
    in_fence = False
    for lineno, line in enumerate(readme.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        prose_only = re.sub(r"`[^`]*`", "", line)
        prose_only = re.sub(r"\([^)]*metaswarm[^)]*\)", "()", prose_only)
        assert not re.search(r"\bmetaswarms?\b", prose_only), (
            f"Use capital-M Metaswarm(s) in README.md prose at line {lineno}: {line}"
        )

    # Dedicated Formal Verification section & key verified artifacts
    assert "## Formal Verification & Engineering Guardrails" in readme
    for needle in (
        "EOSClaimReorder.tla",
        "11,448",
        "NoNestedLockDeadlock",
        "EOSControlSync.tla",
        "2,922,408",
        "PauseBeatsConcurrentResume",
        "scripts/run_tlc.py",
        "scripts/export_eos_tables_to_lean.py",
        "scripts/check_eos_invariants.py",
        "tests/test_chaos_and_sim.py",
        "examples/collision-lab/metaswarm_sim.py",
        "623",
        "docs/VERIFICATION.md",
        ".github/workflows/formal.yml",
    ):
        assert needle in readme, f"README.md Formal Verification section missing {needle!r}"

    # Antigravity must appear first in Multi-Agent Provenance credits
    credits_idx = readme.index("### Multi-Agent Provenance")
    credits_block = readme[credits_idx:]
    ag_pos = credits_block.index("1. **Antigravity**")
    cc_pos = credits_block.index("2. **Claude Code**")
    cx_pos = credits_block.index("3. **Codex**")
    gb_pos = credits_block.index("4. **Grok Build (formerly Cursor)**")
    assert ag_pos < cc_pos < cx_pos < gb_pos


def test_quickstart_modernized_and_synchronized_with_readme() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quickstart = (ROOT / "QUICKSTART.md").read_text(encoding="utf-8")

    assert f"v{EOS_VERSION}" in quickstart
    assert f"v{EOS_VERSION}" in readme
    assert "meridian" not in quickstart.lower()
    assert "Demo Project" in quickstart

    required_commands = (
        "scripts/install.py --destination /path/to/your-repo --with-starter",
        "epic.py site serve --writable",
        "epic.py ready --epic specs/EPIC_000_EOS",
        "epic.py claim S1-01",
        "epic.py comment S1-01",
        "epic.py release S1-01",
        "epic.py board post",
        "epic.py board pause",
        "epic.py board resume",
        "epic.py validate --strict --epic specs/EPIC_000_EOS",
        "epic.py stale --strict",
        "scripts/install.py --destination /path/to/your-repo --upgrade",
    )
    for cmd in required_commands:
        assert cmd in quickstart, f"QUICKSTART.md missing v0.7 command snippet: {cmd}"
        assert cmd in readme, f"README.md missing synchronized v0.7 command snippet: {cmd}"
