"""Information-architecture, anchor, asset, and parity tests for README.md and QUICKSTART.md."""

from __future__ import annotations

import re
import shlex
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

from cns_version import CNS_VERSION  # noqa: E402


EXPECTED_HERO_SCREENSHOTS = (
    "docs/images/swarmcns-cover.png",
    "docs/images/dashboard-overview.png",
    "docs/images/dashboard-kanban.png",
    "docs/images/dashboard-board.png",
    "docs/images/dashboard-autopilot.png",
    "docs/images/dashboard-knowledge.png",
)

EXPECTED_DEMO_SCREENSHOTS = (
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
    "docs/images/dashboard-autopilot.png",
)


def _strip_inline_markdown(text: str) -> str:
    # Convert [label](url) -> label, preserve underscores inside backticks, strip emphasis markers
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    parts = re.split(r"(`[^`]*`)", text)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part.strip("`"))
        else:
            cleaned = re.sub(r"[*~]+", "", part)
            cleaned = re.sub(r"(?<!\w)_+|_+(?!\w)", "", cleaned)
            out.append(cleaned)
    return "".join(out).strip()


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

    # 1. Wordmark banner sits right at the top above H1 and README stays concise as a front door
    cover_idx = readme.index("docs/images/swarmcns-cover.png")
    h1_idx = readme.index("# SwarmCNS™")
    assert cover_idx < h1_idx, "Wordmark banner must appear at the very top above H1"
    assert 160 <= len(lines) <= 360, f"README.md should stay concise (~200-320 lines), got {len(lines)}"

    # 2. Every internal #anchor link in README.md must resolve to a real heading slug
    internal_anchors = [
        target[1:]
        for _, target in _extract_markdown_links(readme)
        if target.startswith("#")
    ]
    missing = [anchor for anchor in internal_anchors if anchor not in slug_set]
    assert not missing, f"Broken README.md #anchor links: {missing}"

    # 3. Required front-door sections and zero-loss destination links exist in README.md
    h2_titles = [title for lvl, title, _slug, _idx in headings if lvl == 2]
    for expected_h2 in (
        "Live Dashboard & Visual Tour",
        "Why SwarmCNS Exists",
        "Breakthrough Capabilities",
        "Quick Start (60 Seconds)",
        "Ways to Use SwarmCNS",
        "Platform Capabilities at a Glance",
        f"What's New in `v{CNS_VERSION}`",
        "Essential CLI (6 Daily Commands)",
        "Fair Source License, How It Was Built & Community",
    ):
        assert expected_h2 in h2_titles, f"README.md missing front-door section: {expected_h2!r}"

    for dest_rel in (
        "docs/CLI_REFERENCE.md",
        "docs/DASHBOARD_TOUR.md",
        "docs/INSTALLATION.md",
        "docs/VERIFICATION.md",
        "llms.txt",
    ):
        assert dest_rel in readme, f"README.md missing link to {dest_rel}"
        assert (ROOT / dest_rel).is_file(), f"Missing destination doc: {dest_rel}"

    # 4. Reference docs extracted from README.md follow DOCS_STYLE_GUIDE TOC + Back-to-Top rules
    for ref_rel in ("docs/CLI_REFERENCE.md", "docs/DASHBOARD_TOUR.md", "docs/INSTALLATION.md"):
        ref_text = (ROOT / ref_rel).read_text(encoding="utf-8")
        ref_lines = ref_text.splitlines()
        ref_headings = _extract_headings(ref_text)
        ref_h2 = [(title, slug, idx) for lvl, title, slug, idx in ref_headings if lvl == 2]
        toc_entries = [(title, slug, idx) for title, slug, idx in ref_h2 if slug == "table-of-contents"]
        assert len(toc_entries) == 1, f"{ref_rel} must have exactly one ## Table of Contents"
        toc_idx = toc_entries[0][2]
        major_sections = [(title, slug, idx) for title, slug, idx in ref_h2 if idx > toc_idx]
        assert major_sections, f"Expected major sections below TOC in {ref_rel}"
        toc_block = "\n".join(ref_lines[toc_idx : major_sections[0][2]])
        toc_anchors = set(re.findall(r"\(#([a-z0-9_-]+)\)", toc_block))
        for title, slug, _ in major_sections:
            assert slug in toc_anchors, f"{ref_rel}: section '## {title}' (#{slug}) missing from TOC"
        for pos, (title, _slug, start_idx) in enumerate(major_sections):
            end_idx = major_sections[pos + 1][2] if pos + 1 < len(major_sections) else len(ref_lines)
            section_tail = "\n".join(ref_lines[start_idx:end_idx]).rstrip()
            section_body_lines = [ln for ln in section_tail.splitlines() if ln.strip() != "---"]
            last_non_empty = next((ln.strip() for ln in reversed(section_body_lines) if ln.strip()), "")
            assert last_non_empty == "[↑ Back to Top](#table-of-contents)", (
                f"{ref_rel}: section '## {title}' must end with '[↑ Back to Top](#table-of-contents)', got: {last_non_empty!r}"
            )


def test_readme_and_quickstart_relative_links_and_assets_exist() -> None:
    for doc_name in ("README.md", "QUICKSTART.md", "docs/CLI_REFERENCE.md", "docs/DASHBOARD_TOUR.md", "docs/INSTALLATION.md", "llms.txt"):
        doc_path = ROOT / doc_name
        text = doc_path.read_text(encoding="utf-8")
        for _label, target in _extract_markdown_links(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            rel_path = target.split("#", 1)[0]
            assert (doc_path.parent / rel_path).exists(), f"{doc_name} references missing path: {rel_path}"

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for img_rel in EXPECTED_HERO_SCREENSHOTS:
        assert img_rel in readme, f"README.md missing hero/tour screenshot {img_rel}"
        assert (ROOT / img_rel).is_file(), f"Missing image file on disk: {img_rel}"

    tour = (ROOT / "docs" / "DASHBOARD_TOUR.md").read_text(encoding="utf-8")
    for img_rel in EXPECTED_DEMO_SCREENSHOTS:
        rel_in_docs = img_rel.removeprefix("docs/")
        assert rel_in_docs in tour, f"docs/DASHBOARD_TOUR.md missing required screenshot {rel_in_docs}"
        assert (ROOT / img_rel).is_file(), f"Missing image file on disk: {img_rel}"


def test_readme_formal_section_branding_and_credits() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    verification = (ROOT / "docs" / "VERIFICATION.md").read_text(encoding="utf-8")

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

    # README links to docs/VERIFICATION.md and docs/VERIFICATION.md preserves all formal artifacts
    assert "docs/VERIFICATION.md" in readme
    assert "## Formal Proof & Benchmark Inventory" in verification
    for needle in (
        "CnsClaimReorder.tla",
        "11,448",
        "NoNestedLockDeadlock",
        "CnsControlSync.tla",
        "2,922,408",
        "PauseBeatsConcurrentResume",
        "CnsCommunityApplicationFlow.tla",
        "401",
        "RevokedNeverReplaysInvite",
        "CnsPortfolioCsrfIsolation.tla",
        "270",
        "NoCrossRepoCsrfMutation",
        "CnsWorktreeRewind.tla",
        "CnsAutopilotKillSwitch.tla",
        "CnsStaleLockRace.tla",
        "GovernanceMatrix.lean",
        "ControlLattice.lean",
        "ZeroTrustClaimMatrix.lean",
        "McpProfileMatrix.lean",
        "CommunityMembershipMatrix.lean",
        "PublicExportFilterMatrix.lean",
        "PortfolioHttpGateMatrix.lean",
        "LeanProofAuditMatrix.lean",
        "OrchestratorAuthorityMatrix.lean",
        "WebhookSsrfMatrix.lean",
        "SkepticDoneGateMatrix.lean",
        "TrackerImportGateMatrix.lean",
        "ForkedSessionGateMatrix.lean",
        "RetryLoopStallGateMatrix.lean",
        "CardPrivacyGateMatrix.lean",
        "DirtyDiffGateMatrix.lean",
        "BacklogPromotionGateMatrix.lean",
        "CrossModelAuditGateMatrix.lean",
        "PrProofGateMatrix.lean",
        "InitSafetyGateMatrix.lean",
        "ReplayExportFilterMatrix.lean",
        "McpResourcePrivacyMatrix.lean",
        "WorktreeReleaseGateMatrix.lean",
        "RewindGateMatrix.lean",
        "TopControlGateMatrix.lean",
        "FinopsAttributionGateMatrix.lean",
        "RecallPrivacyBridgeMatrix.lean",
        "RecallEmbeddingSsrfMatrix.lean",
        "WakeOnTriggerGateMatrix.lean",
        "BakeoffDispatchGateMatrix.lean",
        "OtlpReceiverGateMatrix.lean",
        "AutopilotCapabilityGateMatrix.lean",
        "BudgetPacingBandGateMatrix.lean",
        "ReflexDispatchGateMatrix.lean",
        "AdmittedSkillPromotionGateMatrix.lean",
        "AutopilotDispatchGateMatrix.lean",
        "InboxQuarantineGateMatrix.lean",
        "EmailIntakeGateMatrix.lean",
        "StaleLockRemediationGateMatrix.lean",
        "ReleaseGateDriftMatrix.lean",
        "FactoryApplyPolicyMatrix.lean",
        "OutboundReplyGateMatrix.lean",
        "SelfHealRetryGateMatrix.lean",
        "AutoPrGateMatrix.lean",
        "CrossRepoLinkGateMatrix.lean",
        "KnowledgeCurationGateMatrix.lean",
        "MandateEnforcementGateMatrix.lean",
        "PolicyAmendmentGateMatrix.lean",
        "DecisionBlockGateMatrix.lean",
        "ControlLoopAuthorityGateMatrix.lean",
        "SkillPolicySandboxGateMatrix.lean",
        "HumanWaitGateMatrix.lean",
        "CapabilityPreflightGateMatrix.lean",
        "McpHttpAuthGateMatrix.lean",
        "CardArchiveTrashGateMatrix.lean",
        "OwnerEmailCosGateMatrix.lean",
        "DestructiveGuardGateMatrix.lean",
        "VisibilityExceptionGateMatrix.lean",
        "ModelRoutingBudgetGateMatrix.lean",
        "ExternalSkillAdmissionGateMatrix.lean",
        "CnsAutopilotSelfHealLoop.tla",
        "CnsPolicyEpochDecisionBlock.tla",
        "CnsSwarmAutopilotBridge.tla",
        "RemoteCasLeaseGateMatrix.lean",
        "ForkContributorClaimGateMatrix.lean",
        "PlanAndQaGateMatrix.lean",
        "IntakeRoutingGateMatrix.lean",
        "HousekeepActionGateMatrix.lean",
        "AmbientConflictGateMatrix.lean",
        "OpenApiCallGateMatrix.lean",
        "CnsAmbientConflictArbiter.tla",
        "ChainLaunchGateMatrix.lean",
        "FollowOnTriageGateMatrix.lean",
        "ReviewStatusGateMatrix.lean",
        "NextBatchPolicyGateMatrix.lean",
        "CnsChainFollowOnLifecycle.tla",
        "UpstreamDriftGateMatrix.lean",
        "78 Lean 4 modules with `683` public theorems",
        "scripts/run_tlc.py",
        "scripts/export_cns_tables_to_lean.py",
        "scripts/check_cns_invariants.py",
        "tests/test_chaos_and_sim.py",
        "tests/test_v140_chaos_fuzz.py",
        "tests/test_worktree_rewind_chaos.py",
        "tests/test_top_finops_chaos.py",
        "tests/test_v160_formal_and_chaos.py",
        "tests/test_v170_formal_and_chaos.py",
        "tests/test_v18_chaos_fuzz.py",
        "examples/collision-lab/metaswarm_sim.py",
        "623",
        ".github/workflows/formal.yml",
    ):
        assert needle in verification, f"docs/VERIFICATION.md missing {needle!r}"

    # Antigravity must appear first in Multi-Agent Provenance credits
    credits_idx = readme.index("### How SwarmCNS Was Built & Multi-Agent Provenance")
    credits_block = readme[credits_idx:]
    ag_pos = credits_block.index("1. **Antigravity**")
    cc_pos = credits_block.index("2. **Claude Code**")
    cx_pos = credits_block.index("3. **Codex**")
    gb_pos = credits_block.index("4. **Grok Build (formerly Cursor)**")
    assert ag_pos < cc_pos < cx_pos < gb_pos


def test_quickstart_modernized_and_synchronized_with_readme() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quickstart = (ROOT / "QUICKSTART.md").read_text(encoding="utf-8")
    cli_ref = (ROOT / "docs" / "CLI_REFERENCE.md").read_text(encoding="utf-8")
    install_doc = (ROOT / "docs" / "INSTALLATION.md").read_text(encoding="utf-8")
    handbooks_idx = (ROOT / "docs" / "handbooks" / "README.md").read_text(encoding="utf-8")

    assert f"v{CNS_VERSION}" in quickstart
    assert f"v{CNS_VERSION}" in readme
    assert "47" in readme and "Handbooks" in readme
    assert "47 Operational Handbooks" in quickstart
    assert "docs/CLI_REFERENCE.md" in readme
    assert "docs/INSTALLATION.md" in readme
    assert "WORKFLOWS_TEAMS_PERSONAS_AND_PANELS_HANDBOOK.md" in readme
    assert "QUALITY_GATES_REMOTE_LEASES_AND_FORK_MODE_HANDBOOK.md" in handbooks_idx
    assert "meridian" not in quickstart.lower()
    assert "Demo Project" in quickstart

    assert "## Essential CLI (6 Daily Commands)" in readme
    assert "# SwarmCNS™ CLI Reference" in cli_ref
    assert "## 6. CLI Cheat Sheet" in quickstart
    assert "instructions/GET_STARTED_PROMPT.md" in readme
    assert "instructions/GET_STARTED_PROMPT.md" in quickstart
    assert (ROOT / "instructions" / "GET_STARTED_PROMPT.md").is_file()
    assert "instructions/DRY_RUN_PROMPT.md" in readme
    assert "instructions/DRY_RUN_PROMPT.md" in quickstart
    assert (ROOT / "instructions" / "DRY_RUN_PROMPT.md").is_file()
    adopt_prompt = (ROOT / "instructions" / "ADOPT_EXISTING_REPO_PROMPT.md").read_text(encoding="utf-8")
    assert ".eos-board/" in adopt_prompt and ".eos-local/" in adopt_prompt
    agent_rules = (ROOT / "instructions" / "CNS_AGENT_RULES.md").read_text(encoding="utf-8")
    assert "Tool-Agnostic `/swarm` Handling" in agent_rules

    combined_ref = cli_ref + "\n" + install_doc
    required_commands = (
        "scripts/install.py --destination /path/to/your-repo --with-starter",
        "epic.py site serve --writable",
        "epic.py ready --epic specs/EPIC_001_APP",
        "epic.py claim S1-01",
        "epic.py comment S1-01",
        "epic.py release S1-01",
        "epic.py board post",
        "epic.py board pause",
        "epic.py board resume",
        "epic.py validate --strict --epic specs/EPIC_001_APP",
        "epic.py stale --strict",
        "scripts/install.py --destination /path/to/your-repo --upgrade",
    )
    for cmd in required_commands:
        assert cmd in quickstart, f"QUICKSTART.md missing command snippet: {cmd}"
        assert cmd in combined_ref, f"docs/CLI_REFERENCE.md + docs/INSTALLATION.md missing synchronized command snippet: {cmd}"

    # All 7 Quick-Start Runbooks must be present in QUICKSTART.md and docs/handbooks/README.md
    for workflow in (
        "Solo Coding",
        "Local Multi-IDE Swarm",
        "Community Team Swarm",
        "Lean 4 Proof Swarm",
        "AutoResearch / Eval Ratchet",
        "Master Orchestrator / Chief of Staff",
        "Demo",
        "Collision Lab",
    ):
        assert workflow in quickstart, f"QUICKSTART.md missing workflow runbook: {workflow}"
        assert workflow in handbooks_idx, f"docs/handbooks/README.md missing workflow runbook: {workflow}"


def test_core_docs_have_no_broken_anchors_relative_links_or_list_errors() -> None:
    core_docs = (
        "README.md",
        "QUICKSTART.md",
        "llms.txt",
        "docs/CLI_REFERENCE.md",
        "docs/DASHBOARD_TOUR.md",
        "docs/INSTALLATION.md",
        "docs/FAQ.md",
        "docs/ARCHITECTURE.md",
        "SECURITY.md",
        "modules/README.md",
    )
    for rel_doc in core_docs:
        doc_path = ROOT / rel_doc
        text = doc_path.read_text(encoding="utf-8")
        headings = _extract_headings(text)
        slug_set = {slug for _, _, slug, _ in headings}

        # Check internal #anchors, relative file links, and cross-file #anchors
        for _label, target in _extract_markdown_links(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                anchor = target[1:]
                assert anchor in slug_set, f"{rel_doc} has broken internal anchor #{anchor}"
                continue
            rel_part, _, frag = target.partition("#")
            resolved = (doc_path.parent / rel_part).resolve()
            assert resolved.exists(), f"{rel_doc} links to missing path {target!r} (resolved {resolved})"
            if frag and resolved.is_file() and resolved.suffix.lower() == ".md":
                target_slugs = {s for _, _, s, _ in _extract_headings(resolved.read_text(encoding="utf-8"))}
                assert frag in target_slugs, f"{rel_doc} links to missing anchor #{frag} in {rel_part}"

        # Check CommonMark balanced fences & blank line before top-level lists after paragraphs
        lines = text.splitlines()
        in_fence = False
        fence_char = ""
        for idx, line in enumerate(lines):
            stripped = line.lstrip()
            if stripped.startswith(("```", "~~~")):
                ch = stripped[:3]
                if not in_fence:
                    in_fence = True
                    fence_char = ch
                elif fence_char == ch:
                    in_fence = False
                continue
            if in_fence:
                continue
            if re.match(r"^(?:[-*+]|\d+\.)\s+", line):
                if idx > 0:
                    prev = lines[idx - 1].strip()
                    if (
                        prev
                        and not re.match(r"^(?:[-*+]|\d+\.)\s+", lines[idx - 1])
                        and not prev.startswith(("#", ">", "|", "<", "---"))
                        and not prev.endswith((":", ":**", ":*"))
                        and not lines[idx - 1].startswith(("  ", "\t"))
                    ):
                        raise AssertionError(
                            f"{rel_doc}:{idx + 1} list item needs a preceding blank line: {line!r} (after {prev!r})"
                        )
        assert not in_fence, f"{rel_doc} has an unclosed fenced code block"


def test_all_docs_markdown_anchors_are_valid() -> None:
    """Ratchet: every internal and cross-file #anchor across docs/**/*.md (excl. i18n) must resolve."""
    slug_cache: dict[Path, set[str]] = {}

    def _slugs_for(path: Path) -> set[str]:
        if path not in slug_cache:
            slug_cache[path] = {s for _, _, s, _ in _extract_headings(path.read_text(encoding="utf-8"))}
        return slug_cache[path]

    for doc_path in sorted((ROOT / "docs").rglob("*.md")):
        if "i18n" in doc_path.relative_to(ROOT / "docs").parts:
            continue
        rel_doc = doc_path.relative_to(ROOT).as_posix()
        text = doc_path.read_text(encoding="utf-8")
        own_slugs = _slugs_for(doc_path)
        for _label, target in _extract_markdown_links(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                anchor = target[1:]
                assert anchor in own_slugs, f"{rel_doc} has broken internal anchor #{anchor}"
                continue
            rel_part, _, frag = target.partition("#")
            if not frag:
                continue
            resolved = (doc_path.parent / rel_part).resolve()
            if rel_part.lower().endswith(".md"):
                assert resolved.is_file(), f"{rel_doc} links to missing markdown target {target!r}"
                assert frag in _slugs_for(resolved), f"{rel_doc} links to missing anchor #{frag} in {rel_part}"


def test_runbook_cli_commands_and_blueprint_vars_parse_cleanly(tmp_path: Path) -> None:
    import epic
    import cns_blueprints
    import cns_config
    import cns_mcp

    # Build full parser with all 8 optional modules enabled so dispatch/lean/exp/rel/ops/gh/sync subcommands parse too
    mod_repo = tmp_path / "doc_cli_repo"
    (mod_repo / "eos" / "modules").mkdir(parents=True)
    for mod in ("theory", "lean", "experiments", "releases", "ops", "github_bridge", "trackers", "autopilot"):
        shutil.copytree(
            ROOT / "modules" / mod,
            mod_repo / "eos" / "modules" / mod,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    (mod_repo / "eos" / "cns_repo_config.yaml").write_text(
        "repo_id: doc-cli\nmodules: [theory, lean, experiments, releases, ops, github_bridge, trackers, autopilot]\n",
        encoding="utf-8",
    )
    cns_config.clear_module_hook_cache()
    parser = epic.build_parser(_pre_repo_root=mod_repo)

    checked_cmds = 0
    checked_bp_vars = 0
    for doc_rel in ("README.md", "QUICKSTART.md", "docs/CLI_REFERENCE.md", "docs/INSTALLATION.md", "docs/handbooks/README.md"):
        text = (ROOT / doc_rel).read_text(encoding="utf-8")
        in_fence = False
        for lineno, raw_line in enumerate(text.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            # Check fenced CLI invocations as well as inline exp/lean/team snippets with flags
            candidates: list[str] = []
            if in_fence:
                m = re.match(r"^(?:python3?\s+(?:\S*/)?epic\.py|~/\.eos/bin/eos|~/\.cns/bin/cns|cns)\s+(.*)$", stripped)
                if m:
                    candidates.append(m.group(1))
            elif "exp evaluate" in stripped:
                for inline in re.findall(r"`(epic\.py\s+[^`]+)`", stripped):
                    if "--" not in inline or " | " in inline or "<" in inline or "..." in inline or "ID" in inline:
                        continue
                    candidates.append(inline[len("epic.py "):])
            for rest in candidates:
                argv = shlex.split(rest)
                try:
                    ns = parser.parse_args(argv)
                except SystemExit as exc:
                    raise AssertionError(f"{doc_rel}:{lineno} failed argparse ({exc}): {rest!r}") from exc
                checked_cmds += 1
                if getattr(ns, "cmd", None) == "blueprint" and getattr(ns, "blueprint_cmd", None) == "apply":
                    bp = cns_blueprints.load_blueprint(ns.name)
                    known_vars = set((bp.get("vars") or {}).keys()) | set(bp.get("required_vars") or [])
                    parsed_vars = cns_blueprints.parse_var_assignments(getattr(ns, "bp_vars", None))
                    unknown = sorted(k for k in parsed_vars if k not in known_vars)
                    assert not unknown, (
                        f"{doc_rel}:{lineno} passes unknown --var {unknown} to blueprint {ns.name!r} "
                        f"(known: {sorted(known_vars)})"
                    )
                    checked_bp_vars += 1

    assert checked_cmds >= 40
    assert checked_bp_vars >= 4

    # CLI Reference readonly MCP profile table must enumerate every read-tier tool (43 total)
    cli_ref_text = (ROOT / "docs" / "CLI_REFERENCE.md").read_text(encoding="utf-8")
    readonly_row = next(
        (ln for ln in cli_ref_text.splitlines() if ln.startswith("| **`readonly`** |")),
        "",
    )
    assert readonly_row, "docs/CLI_REFERENCE.md missing **`readonly`** MCP profile row"
    read_tools = sorted(k for k, spec in cns_mcp._build_tool_registry().items() if spec.tier == "read")
    assert len(read_tools) == 43
    for tool_name in read_tools:
        assert f"`{tool_name}`" in readonly_row, f"docs/CLI_REFERENCE.md readonly table missing MCP tool {tool_name!r}"


def test_i18n_frontdoor_translations_sync_links_anchors_and_cli(tmp_path: Path) -> None:
    """Verify all 7 front-door locales match canonical SHA-256, resolve every link/anchor, and parse CLI fences."""
    import hashlib
    import epic
    import cns_config

    locales = ("zh-CN", "ja", "ko", "es", "pt-BR", "de", "fr")
    i18n_dir = ROOT / "docs" / "i18n"
    assert i18n_dir.is_dir(), "Missing docs/i18n/ directory"

    # Canonical README.md & QUICKSTART.md must link to all 7 localized copies in their top language bar
    for src_name in ("README.md", "QUICKSTART.md"):
        src_text = (ROOT / src_name).read_text(encoding="utf-8")
        stem = src_name[:-3]
        for lang in locales:
            assert f"docs/i18n/{stem}.{lang}.md" in src_text, (
                f"{src_name} language bar missing link to docs/i18n/{stem}.{lang}.md"
            )

    # Build full CLI parser with all 8 optional modules enabled
    mod_repo = tmp_path / "i18n_cli_repo"
    (mod_repo / "eos" / "modules").mkdir(parents=True)
    for mod in ("theory", "lean", "experiments", "releases", "ops", "github_bridge", "trackers", "autopilot"):
        shutil.copytree(
            ROOT / "modules" / mod,
            mod_repo / "eos" / "modules" / mod,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    (mod_repo / "eos" / "cns_repo_config.yaml").write_text(
        "repo_id: i18n-cli\nmodules: [theory, lean, experiments, releases, ops, github_bridge, trackers, autopilot]\n",
        encoding="utf-8",
    )
    cns_config.clear_module_hook_cache()
    parser = epic.build_parser(_pre_repo_root=mod_repo)

    canonical_shas = {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in ("README.md", "QUICKSTART.md")
    }

    total_checked_cmds = 0
    for src_name in ("README.md", "QUICKSTART.md"):
        stem = src_name[:-3]
        expected_sha = canonical_shas[src_name]
        for lang in locales:
            loc_path = i18n_dir / f"{stem}.{lang}.md"
            rel_label = f"docs/i18n/{stem}.{lang}.md"
            assert loc_path.is_file(), f"Missing localized doc: {rel_label}"
            text = loc_path.read_text(encoding="utf-8")
            lines = text.splitlines()
            assert lines[0].strip() == f"<!-- cns-i18n-source: {src_name} -->", (
                f"{rel_label}:1 missing source header"
            )
            assert lines[1].strip() == f"<!-- cns-i18n-source-sha256: {expected_sha} -->", (
                f"{rel_label}:2 SHA-256 mismatch (expected {expected_sha})"
            )
            assert f"v{CNS_VERSION}" in text, f"{rel_label} missing v{CNS_VERSION}"
            assert f"../../{src_name}" in text, f"{rel_label} missing canonical English back-link"

            # Verify every internal #anchor, relative path, and cross-file #anchor resolves
            headings = _extract_headings(text)
            slug_set = {slug for _, _, slug, _ in headings}
            for _label, target in _extract_markdown_links(text):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                if target.startswith("#"):
                    anchor = target[1:]
                    assert anchor in slug_set, f"{rel_label} has broken internal anchor #{anchor}"
                    continue
                rel_part, _, frag = target.partition("#")
                resolved = (loc_path.parent / rel_part).resolve()
                assert resolved.exists(), f"{rel_label} links to missing path {target!r} (resolved {resolved})"
                if frag and resolved.is_file() and resolved.suffix.lower() == ".md":
                    target_slugs = {
                        s for _, _, s, _ in _extract_headings(resolved.read_text(encoding="utf-8"))
                    }
                    assert frag in target_slugs, (
                        f"{rel_label} links to missing anchor #{frag} in {rel_part}"
                    )

            # Verify balanced code fences and parse every fenced epic.py / ~/.eos/bin/eos command
            in_fence = False
            fence_char = ""
            for lineno, raw_line in enumerate(lines, 1):
                stripped = raw_line.strip()
                if stripped.startswith(("```", "~~~")):
                    ch = stripped[:3]
                    if not in_fence:
                        in_fence = True
                        fence_char = ch
                    elif fence_char == ch:
                        in_fence = False
                    continue
                if in_fence:
                    m = re.match(r"^(?:python3?\s+(?:\S*/)?epic\.py|~/\.eos/bin/eos|~/\.cns/bin/cns|cns)\s+(.*)$", stripped)
                    if m:
                        argv = shlex.split(m.group(1))
                        try:
                            parser.parse_args(argv)
                        except SystemExit as exc:
                            raise AssertionError(
                                f"{rel_label}:{lineno} failed argparse ({exc}): {m.group(1)!r}"
                            ) from exc
                        total_checked_cmds += 1
            assert not in_fence, f"{rel_label} has an unclosed fenced code block"

            if src_name == "README.md":
                for img_rel in EXPECTED_HERO_SCREENSHOTS:
                    assert f"../../{img_rel}" in text, f"{rel_label} missing hero/tour screenshot ../../{img_rel}"
                for dest_rel in ("docs/CLI_REFERENCE.md", "docs/DASHBOARD_TOUR.md", "docs/INSTALLATION.md", "llms.txt"):
                    assert f"../../{dest_rel}" in text, f"{rel_label} missing link to ../../{dest_rel}"

    assert total_checked_cmds >= 200, f"Expected >=200 parsed CLI commands across 14 i18n files, got {total_checked_cmds}"


def test_i18n_frontdoor_sync_ratchet_catches_drift_and_leaks(tmp_path: Path) -> None:
    """Negative test: check_i18n_frontdoor_sync catches stale SHA-256 drift, missing locales, and leaked IDs."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_cns_invariants", ROOT / "scripts" / "check_cns_invariants.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # Positive pass on real repo
    real_errors: list[str] = []
    mod.check_i18n_frontdoor_sync(real_errors, repo_root=ROOT)
    assert not real_errors, f"Unexpected real-repo i18n errors: {real_errors}"

    # Synthetic repo with drifted SHA-256, BiDi Trojan Source char, & leaked EPIC_025_FOO / IDE-12 IDs
    fake_repo = tmp_path / "fake_i18n_repo"
    (fake_repo / "docs" / "i18n").mkdir(parents=True)
    (fake_repo / "README.md").write_text("# EOS\nhello\n", encoding="utf-8")
    (fake_repo / "QUICKSTART.md").write_text("# QS\nhello\n", encoding="utf-8")
    bad_sha = "0" * 64
    (fake_repo / "docs" / "i18n" / "README.zh-CN.md").write_text(
        f"<!-- eos-i18n-source: README.md -->\n<!-- cns-i18n-source-sha256: {bad_sha} -->\n"
        + ("line\n" * 20)
        + "See EPIC_025_FOO and IDE-12 for details.\n"
        + "BiDi test \u202e hidden.\n",
        encoding="utf-8",
    )
    neg_errors: list[str] = []
    mod.check_i18n_frontdoor_sync(neg_errors, repo_root=fake_repo)
    assert any("drift" in e.lower() for e in neg_errors), f"Expected SHA-256 drift error, got {neg_errors}"
    assert any("EPIC_025_FOO" in e for e in neg_errors), f"Expected leaked epic ID error, got {neg_errors}"
    assert any("IDE-12" in e for e in neg_errors), f"Expected leaked idea ID error, got {neg_errors}"
    assert any("BiDi Trojan Source" in e and "U+202E" in e for e in neg_errors), f"Expected BiDi error, got {neg_errors}"
    assert any("Missing front-door translation" in e for e in neg_errors), f"Expected missing locale error, got {neg_errors}"
