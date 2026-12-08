# EPIC_018_DOC — Master Orchestration: EOS `v1.2.1` Multi-Language Front-Door Docs

## 1. Objective

Expand EOS's global developer reach using the maintainable **80/20 front-door localization pattern**: translate canonical `README.md` and `QUICKSTART.md` into the **7 top non-English global developer languages** (`zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr`) under `docs/i18n/`, add an unobtrusive 1-line language bar at the top of `README.md` and `QUICKSTART.md`, and enforce automated **SHA-256 source-sync, link, `#anchor`, fenced-CLI, and public-hygiene CI ratchets** so translations never drift silently on future releases.

## 2. Canonical vs. Translated Boundary

- **Single Canonical Source of Truth:** English `README.md`, `QUICKSTART.md`, and all 25 operational handbooks in `docs/handbooks/` remain the sole canonical source of truth.
- **Translated Front-Door Artifacts (`14` files under `docs/i18n/`):**
  - `docs/i18n/README.{zh-CN,ja,ko,es,pt-BR,de,fr}.md`
  - `docs/i18n/QUICKSTART.{zh-CN,ja,ko,es,pt-BR,de,fr}.md`
- **SHA-256 Sync Header Contract:** Every file in `docs/i18n/` starts with:
  ```markdown
  <!-- eos-i18n-source: README.md -->
  <!-- eos-i18n-source-sha256: <64-hex-sha256-of-canonical-English-file> -->
  ```
  Verified deterministically by both `scripts/check_eos_invariants.py` (`check_i18n_frontdoor_sync`) and `tests/test_readme_and_quickstart.py`.

## 3. Execution Waves

- **Wave 1 (`G1`, 4 parallel workers):** `S1-01` (`zh-CN` 简体中文), `S1-02` (`ja` 日本語), `S1-03` (`ko` 한국어), `S1-04` (`es` Español).
- **Wave 2 (`G2`, 4 parallel workers):** `S2-01` (`pt-BR` Português), `S2-02` (`de` Deutsch), `S2-03` (`fr` Français), `S2-04` (Multi-IDE Plugin Staleness Detection `DOC-10` + `--target all --upgrade` + `--upgrade-plugins`).
- **Wave 3 (`G3`, coordinator + cold `@verifier`):** `S3-01` — Automated SHA-256/link/anchor/CLI-parse CI ratchets (`scripts/check_eos_invariants.py` + `tests/test_readme_and_quickstart.py`), Checklist A & Checklist B synchronization (`AGENTS.md`, `EOS_ASSISTANT_KNOWLEDGE.md`, `eos_control.py`, `docs/VERIFICATION.md`, `CHANGELOG.md`), cold read-only `@verifier` audit (`0 P0/P1/P2`), full local test/formal/doctor suite, push + CI green, tag & GitHub Release `v1.2.1`, Discussion `#5` update, and workstation refresh.

## 4. Translation & Technical Integrity Invariants

1. **Executable fidelity:** Every shell command, CLI flag, file path, YAML key, environment variable, MCP tool name, Lean/TLA+ file/theorem identifier, and 1-prompt URL string stays 100% verbatim and runnable.
2. **Relative link correctness:** Because files live in `docs/i18n/`, all repo-root links use `../../<path>`, `docs/` assets use `../../docs/<path>` (or `../<path>`), sibling translated docs link directly (`README.<lang>.md` / `QUICKSTART.<lang>.md`), and every internal `#anchor` resolves to a real GitHub-compatible heading slug in that file.
3. **Top UX bar & native-speaker notice:** Every translated file includes the 1-line `🌐` language switcher (with its own language bolded) and a 1-line localized `> [!NOTE]` linking back to canonical English (`../../README.md` or `../../QUICKSTART.md`) and welcoming native-speaker PR improvements.
4. **Zero-drift & public hygiene:** Zero machine-local paths, zero BiDi/Trojan Source characters, zero internal epic/card IDs (`EPIC_*`, `S1-01`, `IDE-09`), zero unclosed fenced code blocks.
