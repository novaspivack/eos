# Provenance

SwarmCNS™ is an original, author-owned framework (`Copyright (c) 2026 Nova Spivack`). SwarmCNS core is distributed under **Fair Source (`FSL-1.1-Apache-2.0`)** (see [LICENSE](LICENSE) — free unlimited internal commercial & personal use, auto-converting to `Apache-2.0` after 2 years; [fsl.software](https://fsl.software), [fair.io](https://fair.io)), while repo-touching CI Actions (`actions/cns-proof-check/`), IDE plugins (`plugins/`), skills, and CI templates (`examples/ci/`) are **`Apache-2.0`**. Historical releases `<= v1.10.x` published under the legacy name (`novaspivack/eos`) remain irrevocably **`AGPL-3.0-only`**, with commercial dual-licensing rights retained by the copyright holder.

## Packaging Scope

- All runtime code under `framework/`, agent operating rules under `instructions/`, installers under `scripts/`, documentation under `docs/`, and tests under `tests/` are generic, self-contained, and free of any private project state, credentials, or external workspace dependencies.
- `examples/EPIC_001_DEM` and `examples/worktrees/` contain synthetic demonstration records only.
- Top-level `specs/` dogfoods SwarmCNS's own public roadmap and is never copied by `scripts/install.py` into target repositories.
- Integrity manifests under `provenance/` record neutral packaged file hashes for verification.
