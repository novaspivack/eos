# 008_000_BPL — Templates, Nested-Loop Blueprints, Optional Highlight Decks & Module Core Foundation

**Epic:** `specs/EPIC_008_BPL`  
**Target Release:** EOS `v1.0.0` (Wave 1 Prerequisite for `EPIC_009_MOD`..`EPIC_013_V10`)  
**Crucible Basis:** Round 1 3-Specialist Adversarial Crucible (`C01` Security Red-Team, `C02` Lean/AutoResearch/Modules Architect, `C03` Dashboard IA & UX Reviewer).

---

## 1. Goal & Architectural Scope

Establish the rock-solid foundation for EOS `v1.0.0` by:
1. Closing all pre-existing security and multi-module composition seams uncovered in the Round-1 Crucible before adding new modules or multi-repo UI surfaces.
2. Delivering a pure-YAML, data-driven **Card Template & Loop Blueprint** engine (`epic.py new --template <name>`, `epic.py blueprint list|apply`) encoding reusable agentic methodologies (Design Crucibles, Formal Verification, Cold-Eye/Align, Cross-Seam Bug Hunting, Human Review Gates, Visual QA, UI Highlight Decks, Karpathy AutoResearch, and Lean 4 Proof Swarms) plus multi-card nested-loop topologies (`hardened-epic`, `nested-program`, `autoresearch`, `lean-proof-campaign`, `research-discovery`).
3. Shipping an **optional**, zero-CDN **UI Highlight Deck** builder (`framework/eos_showcase.py`, `epic.py showcase build`) for UI projects to capture and browse visual evolution across epics.
4. Authoring two new handbooks: `TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md` and `CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md`.

---

## 2. Foundation Seam Fixes (`S1-01` — Mandatory Wave-0 Prerequisite)

All downstream `v1.0.0` epics depend on closing these verified seams cleanly:

1. **Local HTTP Actor & Read-Only Guards (`framework/eos_site.py`):**
   - Fix `_resolve_local_actor()` to fail closed (`403`) in `multi_user` mode whenever a JSON body's `by`/`by_handle` mismatches `local_handle` (matching `eos_mcp.py:551-567`).
   - Add `if not writable:` (`405`) guards on mutating `/api/chat`, `/api/chat/new-phase`, and `/api/settings` POST routes, and block `scope="global"` writes from untrusted repo contexts.
   - Strengthen loopback `Origin` checks to validate **both** hostname and port + `Sec-Fetch-Site`; block `.eos-board`, `.eos-chat`, `.env*`, and symlinks in `/api/doc`.
2. **SSH Public Key Validation (`framework/eos_board.py`):**
   - Harden `_validate_ssh_pub_key()` to allowlist `ssh-ed25519`, `sk-ssh-ed25519@openssh.com`, and `ecdsa-sha2-nistp256/384/521`, decoding and validating the base64 key blob (rejecting `ssh-rsa`, options, wildcards, and unbounded comments).
3. **Composable, Zero-Trust Module Core (`framework/eos_config.py`, `framework/streams.py`, `framework/epic.py`, `scripts/install.py`):**
   - Single `KNOWN_MODULES = ("theory", "lean", "experiments", "releases", "ops")` registry in `eos_config.py` (consumed by `scripts/install.py`).
   - Key `_MODULE_HOOKS` cache by `(resolved_module_dir, name)` so multi-repo servers never leak hooks across repos.
   - Under `EOS_TRUSTED_RUNTIME=1`, restrict `module_dir()` strictly to `0444` `~/.eos/trusted/modules/`; verify `EOS_MANIFEST.json` SHA-256 before `exec_module`.
   - Namespace module Dashboard projections under `snapshot["modules"][name]` (retaining legacy `snapshot["reasoning"]` alias for `theory`).
   - Support typed `CARD_SCHEMA` (`list[str]`, `str`, `int`, `float`, `bool`, `date`, `enum:...`) and module-contributed `EXTRA_STAGES` / `EXTRA_LEDGER_STAGES` dynamically unioned into `CARD_ID_RE`, `MOVED_TO_RE`, and `CARD_ID_REF_RE`.
   - Fix pre-existing defect: include `BUG` in `moved_to_re()` (`eos_config.py`) and `CARD_ID_REF_RE` (`streams.py`).

---

## 3. Card Templates & Loop Blueprints (`S1-02`)

- **Data-only YAML registries:** `framework/eos_templates/cards/<name>.yaml` and `framework/eos_templates/blueprints/<name>.yaml`, extensible by enabled modules (`hooks.TEMPLATES_DIR`) and repo-local `eos/templates/` (zero executable code in templates).
- **10 Built-In Card Templates:** `crucible`, `formal-verify`, `cold-eye-align`, `cross-seam-hunt`, `human-gate` (sets `awaiting: owner` + `question:`), `visual-qa`, `ui-showcase-deck`, `autoresearch-run`, `lean-sorry-fill`, `lean-audit`.
- **5 Built-In Loop Blueprints:**
  1. `hardened-epic`: `crucible` → parallel build wave → `cross-seam-hunt` + `formal-verify` → `cold-eye-align` → `human-gate` (optional `ui-showcase-deck` when `--var has_ui=true`).
  2. `nested-program`: Outer Program Loop epic + Inner Epic Loop wave cards wired via `eos_sentinel.py` (`PENDING`/`READY`/`BLOCKED`, `--require-ci`, `--verify-head`, `high_water_marks`).
  3. `autoresearch` (`experiments`): baseline → parallel `autoresearch-run` fan-out → ratchet eval → next-wave sentinel.
  4. `lean-proof-campaign` (`lean`): frozen interface lock → `lean_dag` sync → parallel `lean-sorry-fill` leaves → `lean-audit` reviewers → assembly + `#print axioms` gate.
  5. `research-discovery` (`theory`): hypothesis → prior art → adversarial critique → proof/simulation → `theory` premise check → freeze.
- **Atomicity:** `epic.py blueprint apply <name> --epic <DIR> [--var k=v ...] [--dry-run]` validates DAG acyclicity, `required_vars`, and `required_modules` up front under a single `epic_lock` (all-or-nothing).

---

## 4. Optional Zero-CDN UI Highlight Decks (`S1-03`)

- Strictly **opt-in** for UI epics (`framework/eos_showcase.py`, `epic.py showcase build --epic <EPIC> [--images-dir ...] [--out ...] [--history]`).
- Produces a single self-contained, zero-CDN HTML slide deck (keyboard `←/→`, click-to-zoom lightbox, filmstrip thumbnails, per-slide caption/card ID/commit SHA/timestamp, dark/light toggle, strict `esc()` escaping) plus optional `--history` multi-epic chronological evolution deck.

---

## 5. Verification & Operational Boundaries

- Zero new runtime dependencies (`Python 3.10+` stdlib + `PyYAML` only).
- All foundation fixes, templates, blueprints, and highlight deck generation verified by `tests/test_blueprints_and_showcase.py`, `tests/test_security_seams.py`, `scripts/check_eos_invariants.py`, and `epic.py validate --strict`.
