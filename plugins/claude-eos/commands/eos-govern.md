---
description: Govern EOS v1.9.1 Constitution (Layer 0.5), 3-Choice Policy Studio mandates, DEC-* resolution/rollback, eos guard /freeze, and wait-human/archive/trash lifecycle.
---

# /eos-govern — Governance, Mandates, Decisions & Lifecycle

Target governance scope / decision / card: `$ARGUMENTS`

1. **Inspect Constitution (`Layer 0.5`) & effective governance (`L0..L4`):**
   ```sh
   python3 eos/epic.py mandate constitution
   python3 eos/epic.py mandate show
   python3 eos/epic.py mandate templates
   ```
   *(Substitute `framework/epic.py` inside the EOS source repo, or `~/.eos/bin/eos --repo <path> ...` for external/`multi_user` repos.)*
2. **3-Choice Policy Studio (`eos/mandates.yaml`):** Lint, simulate, and propose amendments without auto-activating (`mandate activate` and `mandate steer` are strictly human-only with TOCTOU SHA-256 confirmation):
   ```sh
   python3 eos/epic.py mandate lint --file eos/mandates.yaml
   python3 eos/epic.py mandate simulate --file eos/mandates.yaml --scenarios scenarios.json
   python3 eos/epic.py mandate propose-amendment --title "<title>" --layer L2 --patch patch.json --rationale "<why>"
   python3 eos/epic.py mandate activate --file eos/mandates.yaml --expected-sha256 <sha256> --confirm
   ```
3. **`DEC-*` decisions & causal rollback:** Run `--dry-run` first to inspect blast radius and obtain `preview_sha256`:
   ```sh
   python3 eos/epic.py decide list
   python3 eos/epic.py decide resolve <DEC_ID> --resolution "<summary>"
   python3 eos/epic.py decide rollback <DEC_ID> --dry-run
   python3 eos/epic.py decide rollback <DEC_ID> --confirm-sha <preview_sha256> --reason "<why>"
   ```
4. **Emergency freeze, `eos guard` / `/freeze`, cool-off & canary unlock:**
   ```sh
   python3 eos/epic.py autopilot status
   python3 eos/epic.py guard status
   python3 eos/epic.py guard freeze <path> --reason "<why>"
   python3 eos/epic.py autopilot freeze --reason "<why>"
   python3 eos/epic.py autopilot unfreeze --reason "<why>"
   python3 eos/epic.py autopilot canary-unlock --reason "<why>"
   ```
5. **Human-wait & reversible archive/trash lifecycle:**
   ```sh
   python3 eos/epic.py wait-human <CARD_ID> --epic <EPIC_DIR> --kind permission --reason "<what is needed>"
   python3 eos/epic.py resume-human <CARD_ID> --epic <EPIC_DIR> --note "<human approval>"
   python3 eos/epic.py archive <CARD_ID> --epic <EPIC_DIR> --reason "<why>"
   python3 eos/epic.py trash <CARD_ID> --epic <EPIC_DIR> --reason "<why>"
   python3 eos/epic.py purge <CARD_ID> --epic <EPIC_DIR> --confirm-purge
   ```
   *(Keep `resume-human`, `mandate activate|steer`, `decide rollback`, `autopilot freeze|unfreeze|canary-unlock`, and `purge` strictly human-only.)*
