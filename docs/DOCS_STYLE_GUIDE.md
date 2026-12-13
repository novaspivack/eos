# SwarmCNS™ Documentation Style Guide

This guide defines how all public-facing SwarmCNS documentation — `README.md`, `QUICKSTART.md`, `docs/*.md`, `docs/handbooks/*.md`, `SECURITY.md`, `modules/README.md`, GitHub Releases, and GitHub Discussions — should be written so that **both humans and AI agents** can read, scan, and act on it effortlessly.

## Table of Contents

1. [Core Principle: Progressive Disclosure for Both Newcomers & Power Users](#1-core-principle-progressive-disclosure-for-both-newcomers--power-users)
2. [Readability & Paragraph Rhythm](#2-readability--paragraph-rhythm)
3. [Commands & Code Blocks (Copy-Ready Rule)](#3-commands--code-blocks-copy-ready-rule)
4. [Structure, Table of Contents & Cross-Links](#4-structure-table-of-contents--cross-links)
5. [Standard 5-Part Handbook Architecture](#5-standard-5-part-handbook-architecture)
6. [Terminology & Public-Facing Boundaries](#6-terminology--public-facing-boundaries)
7. [Checklist Before Finishing Any Documentation Edit](#7-checklist-before-finishing-any-documentation-edit)

---

## 1. Core Principle: Progressive Disclosure for Both Newcomers & Power Users

SwarmCNS speaks to two audiences at once — **experienced engineers** who want exact flags, schemas, and guarantees, and **developers new to multi-agent / Git-native workflows** who need clear mental models first. Good documentation serves both without sacrificing either:

- **Start plain, then go deep (progressive disclosure):** Open every guide and major section by unpacking **what** this feature is, **why** it is useful, and **how** to use it in plain English — before diving into edge cases and reference details.
- **Never dumb down technical accuracy:** Give power users **all** the options, config keys, CLI flags, security boundaries, and exact behaviors — organized cleanly in Markdown tables and copy-ready code blocks rather than dense paragraphs.
- **Separate the front door from the manuals:**
  - **`README.md` is the front door, not the reference manual.** Lead with the big idea, why it matters, 1–2 concrete highlights, minimal runnable quick-start commands, screenshots, and clear links into `docs/`, `docs/handbooks/`, `SECURITY.md`, and `CHANGELOG.md`.
  - **What's New / Releases / Discussions:** Short, scannable plain-English bullets (big idea + benefit + 1–2 highlights). Put all flags, internal file/function names, and technical details in `CHANGELOG.md`, link each bullet to its matching `CHANGELOG.md#<anchor>`, and link to `CHANGELOG.md` as a whole.
  - **Reference Docs & Handbooks (`docs/`, `docs/handbooks/`):** Hold the complete how-to guides, config schemas, CLI option tables, worked examples, and troubleshooting — readable by both humans and AI agents.

---

## 2. Readability & Paragraph Rhythm

- **Short paragraphs (2–4 sentences max):** Break up any paragraph longer than ~4–5 lines into shorter paragraphs, a scannable bullet list, or a table.
- **No "code-pill soup" inside prose:** Avoid cramming 6–15 inline backtick identifiers (`foo_bar`, `--flag-a`, `ClassNameError`, `a|b|c`) into a single prose sentence or bullet. Explain the concept in plain English first, then show the exact command or config cleanly in a fenced code block or a 2-column table.
- **Keep bullets crisp (1–2 lines ideal):** Start each bullet with a **bold lead-in**, followed by a clear plain-English explanation and (where helpful) a direct link to the detailed doc or handbook.
- **Define SwarmCNS terms naturally on first use** in introductory guides, or link to [docs/VOCABULARY.md](VOCABULARY.md).
- **Use active, direct voice:** Prefer *"Run this command to verify the repository"* over *"Verification of the repository can be performed by executing..."*.

---

## 3. Commands & Code Blocks (Copy-Ready Rule)

- **Put every runnable command on its own line inside a fenced code block** (` ```sh ` or ` ```bash `) so readers get a 1-click copy button on GitHub and in IDEs.
- **Never bury multi-flag runnable commands inline inside a paragraph.** Inline backticks are fine for mentioning a short subcommand name (like `` `epic.py doctor` ``) or a file path (like `` `cns/cns_repo_config.yaml` ``), but any command a human is meant to run belongs in its own fenced block.
- **Annotate multi-step blocks with short `#` comments** explaining what each step does:

```sh
# 1. Verify an external repository before opening it
~/.cns/bin/cns verify-repo --strict --repo /path/to/external-repo

# 2. Launch a sandboxed shell inside the repository
~/.cns/bin/cns sandbox shell --repo /path/to/external-repo
```

- **Keep commands truthful and parse-verified:** Every fenced `epic.py` or `~/.cns/bin/cns` command must use real, current flags verified against `framework/epic.py`'s CLI parser (checked automatically by `tests/test_readme_and_quickstart.py`).

---

## 4. Structure, Table of Contents & Cross-Links

- **Every document starts with a short summary + clickable Table of Contents at the top:**
  1. A 1–2 sentence intro explaining what the document covers and who it is for.
  2. A **`## Table of Contents`** with clickable `#anchor` links to every top-level (`##`) section in the document.
  3. Clean section pacing with `[↑ Back to Top](#table-of-contents)` links on longer guides so readers can jump around effortlessly.
- **Unpack ideas step by step:** Instead of compressing 5 concepts into one dense paragraph, give each concept a clear subheading, a plain-English explanation (what it is + why it helps), a runnable example in a fenced code block, and a reference table of options/flags.
- **Link related docs to each other generously:**
  - From `README.md`, link every capability to its exact handbook or reference doc.
  - From handbooks and guides, cross-link related guides (e.g., [SECURITY.md](../SECURITY.md), [FAQ.md](FAQ.md), [VOCABULARY.md](VOCABULARY.md), [USER_GUIDE.md](USER_GUIDE.md), [CHANGELOG.md](../CHANGELOG.md)).
- **Verify every relative file link and `#anchor`:** Never leave broken links or misspelled heading anchors.
- **Use Markdown tables for structured reference data** (CLI options, config keys, profiles, roles, error codes) instead of long prose enumerations.
- **CommonMark hygiene:** Always keep a blank line before top-level lists after paragraphs, and make sure every fenced code block is cleanly closed.

---

## 5. Standard 5-Part Handbook Architecture

Every operational handbook in `docs/handbooks/` follows a consistent **5-Part Progressive-Disclosure Architecture** so both newcomers and power users find answers in the natural order they read:

- **Title & Summary:** `# <Plain-English Title>` followed by a crisp 1–2 sentence summary of what the handbook covers and who it serves.
- **Clickable Navigation:** `## Table of Contents` linking with exact GitHub-compatible `#anchor` slugs to every `##` section below it.

1. **`## 1. Executive Summary`** — Plain-English explanation of *what* the capability is, *why* it matters, *who* it is for, and its key mental model and non-destructive defaults. Define SwarmCNS-specific terms on first use and keep prose free of backtick soup.
2. **`## 2. Real-World Use Cases`** — Concrete scenarios (role or team, trigger, and practical outcome) presented in a crisp table or scannable bullet list.
3. **`## 3. Concrete High-Level Worked Example`** — One realistic end-to-end walkthrough showing what the workflow actually looks like in SwarmCNS (cards, board messages, verification receipts, Dashboard views).
4. **`## 4. Step-by-Step Setup & Implementation Guide`** — Numbered, actionable steps (*Step 1*, *Step 2*, ...) with copy-ready fenced code blocks.
5. **`## 5. Full Technical Specification & Reference Details`** — 100% of deep technical specifications, architecture internals, CLI flags, YAML/JSON schemas, MCP tools, security boundaries, troubleshooting, and honest operational limits organized cleanly under `###` subheadings (reorganized, never deleted).
6. **`## Related Documentation`** — Cross-links to sibling handbooks and core reference docs, ending every `##` section cleanly with `[↑ Back to Top](#table-of-contents)`.

---

## 6. Terminology & Public-Facing Boundaries

- **Brand casing:** Always write capital-`M` **Metaswarm** / **Metaswarms** in prose (lowercase `metaswarm` only inside code, filenames, or URLs).
- **Zero internal devlog talk in public docs:** Never include internal epic IDs (e.g., `(EPIC_002_SEC)`, `(EPIC_006_TRB)`), internal spec filenames, or "changed from previous draft" meta-commentary in public headings or user-facing prose (keep release history strictly in `CHANGELOG.md` and verification logs in `docs/VERIFICATION.md`).
- **Keep version numbers synchronized** across `framework/cns_version.py`, `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, and `QUICKSTART.md`.
- **Keep examples universal:** Never introduce real personal/private repo names, credentials, or non-synthetic project data.

---

## 7. Checklist Before Finishing Any Documentation Edit

Before committing documentation updates, run:

```sh
python -m pytest -q tests/test_readme_and_quickstart.py
python scripts/check_cns_invariants.py
```

Confirm:
1. No paragraph reads like an unbroken wall of text or backtick soup.
2. Every runnable command sits cleanly on its own line inside a fenced code block.
3. Every technical detail was preserved (reorganized, never deleted or dumbed down).
4. All internal links, `#anchors`, and CLI flags pass automated verification cleanly.
