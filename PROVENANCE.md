# Provenance

EOS (Epic Operating System) is an original, author-owned framework (`Copyright (c) 2026 Nova Spivack`) distributed under the **GNU Affero General Public License v3.0 (`AGPL-3.0`)** (see [LICENSE](LICENSE)), with commercial dual-licensing rights retained by the copyright holder.

## Packaging Scope

- All runtime code under `framework/`, agent operating rules under `instructions/`, installers under `scripts/`, documentation under `docs/`, and tests under `tests/` are generic, self-contained, and free of any private project state, credentials, or external workspace dependencies.
- `examples/EPIC_001_DEM` and `examples/worktrees/` contain synthetic demonstration records only.
- Top-level `specs/` dogfoods EOS's own public roadmap and is never copied by `scripts/install.py` into target repositories.
- Integrity manifests under `provenance/` record neutral packaged file hashes for verification.
