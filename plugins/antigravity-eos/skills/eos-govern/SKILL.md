---
name: eos-govern
description: Govern EOS v1.9.1 Constitution (Layer 0.5), 3-Choice Policy Studio mandates, DEC-* resolution/rollback, eos guard /freeze, and wait-human/archive/trash lifecycle.
license: AGPL-3.0
---

# /eos-govern — Governance, Mandates, Decisions & Lifecycle

Inspect and manage the EOS `v1.9.1` constitutional governance stack, policy mandates, structured `DEC-*` decisions, Autopilot safety controls, `eos guard` destructive-command / `/freeze` protection, and reversible card lifecycle.

## 1. Inspect Constitution (`Layer 0.5`) & Effective Governance (`L0..L4`)

Read live governance state before proposing or taking any policy action:

```sh
python3 eos/epic.py mandate constitution
python3 eos/epic.py mandate show
python3 eos/epic.py mandate templates
```
*(Substitute `framework/epic.py` inside the EOS source repo, or `~/.eos/bin/eos --repo <path> ...` for external/`multi_user` repos.)*

- **Layer 0** (code + Lean 4 floor) and **Layer 0.5** (Default EOS AI Constitution) are unconditionally immutable to autonomous agents.
- Effective governance strictly narrows downward: `Layer 0 -> Layer 0.5 -> Layer 1 (master_policy.yaml) -> Layer 2 (eos/mandates.yaml) -> Layer 3 (TTL override)`.

## 2. 3-Choice Policy Studio (`eos/mandates.yaml`)

Lint, simulate, and propose amendments before human-only activation:

```sh
python3 eos/epic.py mandate lint --file eos/mandates.yaml
python3 eos/epic.py mandate simulate --file eos/mandates.yaml --scenarios scenarios.json
python3 eos/epic.py mandate check-change --paths <path...> --tier L1 --layer L2
python3 eos/epic.py mandate propose-amendment --title "<title>" --layer L2 --patch patch.json --rationale "<why>"
```

- **Human-only activation & narrowing steer:** Only a human owner in the local terminal (or Dashboard UI) may activate a new policy (`TOCTOU` SHA-256 + `mandate_epoch` CAS) or apply a strictly narrowing Layer-3 TTL override:
  ```sh
  python3 eos/epic.py mandate activate --file eos/mandates.yaml --expected-sha256 <sha256> --confirm
  python3 eos/epic.py mandate steer --verdict hold_for_human --scope '{"epic":"EPIC_001"}' --ttl 3600 --reason "<why>"
  ```

## 3. Structured `DEC-*` Decisions & Causal Rollback

Inspect, resolve, or safely preview/execute the 6-step idempotent Causal Decision Rollback Saga:

```sh
python3 eos/epic.py decide list
python3 eos/epic.py decide resolve <DEC_ID> --resolution "<summary>"
python3 eos/epic.py decide rollback <DEC_ID> --dry-run
python3 eos/epic.py decide rollback <DEC_ID> --confirm-sha <preview_sha256> --reason "<why>"
```
Always run `--dry-run` first to inspect blast radius, Diamond-Dependency Guard conflicts (`--keep-decision`), and obtain the `preview_sha256`.

## 4. Emergency Freeze, Cool-Off & Canary Unlock

Inspect Layer-1 Autopilot safety status, budget pacing, and trigger or clear human-only controls:

```sh
python3 eos/epic.py autopilot status
python3 eos/epic.py autopilot budget
python3 eos/epic.py kill-switch status
python3 eos/epic.py guard status
python3 eos/epic.py guard freeze <path> --reason "<why>"
python3 eos/epic.py guard unfreeze
python3 eos/epic.py autopilot freeze --reason "<why>"
python3 eos/epic.py autopilot unfreeze --reason "<why>"
python3 eos/epic.py autopilot canary-unlock --reason "<why>"
```
*(Consecutive rollbacks or rejected Auto-PRs trigger automatic 24h cool-off; human operators must resolve or unfreeze explicitly.)*

## 5. Human-Wait & Reversible Archive / Trash Lifecycle

Pause blocked cards cleanly (`wait-human`), keep `resume-human` strictly human-only, and use reversible card storage before permanent purge:

```sh
python3 eos/epic.py wait-human <CARD_ID> --epic <EPIC_DIR> --kind permission --reason "<what is needed>"
python3 eos/epic.py resume-human <CARD_ID> --epic <EPIC_DIR> --note "<human approval>"
python3 eos/epic.py archive <CARD_ID> --epic <EPIC_DIR> --reason "<why>"
python3 eos/epic.py unarchive <CARD_ID> --epic <EPIC_DIR>
python3 eos/epic.py trash <CARD_ID> --epic <EPIC_DIR> --reason "<why>"
python3 eos/epic.py restore <CARD_ID> --epic <EPIC_DIR>
python3 eos/epic.py purge <CARD_ID> --epic <EPIC_DIR> --confirm-purge
```
*(`resume-human`, `mandate activate`, `mandate steer`, `decide rollback`, `autopilot freeze|unfreeze|canary-unlock`, and `purge` are human-only constitutional boundaries denied to autonomous agents over MCP.)*
