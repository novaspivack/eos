# EOS v1.2.1 — Multi-Language Front-Door Docs (7 Top Global Developer Languages) — Plan

Stages, gates and fixed times only. Work items are cards in `work/`; refer to them by id and keep their detail out of this file.

## Stages

- **S1 (Wave 1 — Asia-Pacific + Spanish Front-Door Translations):** Translate canonical `v1.2.1` `README.md` and `QUICKSTART.md` into `zh-CN`, `ja`, `ko`, and `es` under `docs/i18n/` in parallel. Exit gate: `G1`.
- **S2 (Wave 2 — Portuguese + European Front-Door Translations & Multi-IDE Plugin Updater):** Translate canonical `v1.2.1` `README.md` and `QUICKSTART.md` into `pt-BR`, `de`, and `fr` under `docs/i18n/`, plus implement Multi-IDE Plugin Staleness Detection (`DOC-10`) and 1-command upgrades (`--target all --upgrade`, `--upgrade-plugins`) in parallel. Exit gate: `G2`.
- **S3 (Wave 3 — CI Ratchets, Checklists A & B, Cold Verifier Audit & `v1.2.1` Release):** Wire automated SHA-256 sync + link/anchor/CLI-parse tests and invariant ratchets, complete Checklist A & B synchronization, pass cold `@verifier` audit (`0 P0/P1/P2`), pass full pytest/Lean/TLA+/doctor/strict validation, and ship `v1.2.1`. Exit gate: `G3`.

## Gates

| Gate | Meaning (exit condition) | Cards |
|---|---|---|
| `G1` | `zh-CN`, `ja`, `ko`, `es` `README` + `QUICKSTART` merged, verified (SHA-256, links, anchors, CLI fences), `@verifier` PASS | `S1-01`, `S1-02`, `S1-03`, `S1-04` |
| `G2` | `pt-BR`, `de`, `fr` `README` + `QUICKSTART` + `S2-04` Multi-IDE Plugin Updater (`DOC-10`, `--target all --upgrade`, `--upgrade-plugins`) merged, verified, `@verifier` PASS | `S2-01`, `S2-02`, `S2-03`, `S2-04` |
| `G3` | CI ratchets + pytest + Lean + TLA+ + Checklists A & B + cold `@verifier` (`0 P0/P1/P2`) + `doctor --strict` all PASS; `v1.2.1` ready to push & publish | `S3-01` |

## Fixed times (the only times in this plan)

| Item | Time | Rule |
|---|---|---|
| EOS `v1.2.1` release | 2026-12-08 | Ship after `G3` passes and GitHub Actions CI is 5/5 green on `main`. |
