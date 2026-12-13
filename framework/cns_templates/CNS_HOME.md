# SwarmCNS Home — {{PROJECT_NAME}}

**Last Updated:** `{{DATE}}`  
**Approval Authority:** `{{APPROVAL_AUTHORITY}}` (`push_policy: {{PUSH_POLICY}}`)  
**Git Baseline (`main`):** `<commit-sha>`

---

## Active & Queued Epics

1. **`EPIC_001_XXX`** (`IN PROGRESS` / `READY`) — Short description of current goal and gate. → [001_000_XXX](INCOMPLETE/IN-PROCESS/EPIC_001_XXX/001_000_XXX_MASTER_ORCHESTRATION.md) · [STATE](INCOMPLETE/IN-PROCESS/EPIC_001_XXX/_cns/STATE.md) · [DAG](INCOMPLETE/IN-PROCESS/EPIC_001_XXX/_cns/generated/DAG.md)

## Living Streams & Backlogs

- **Deferred Ideas Backlog (`EPIC_049_IDE`):** Future ideas, tech evaluations, and revisit triggers. → [049_000_IDE](INCOMPLETE/DEFERRED/EPIC_049_IDE/049_000_IDE_IDEAS_AND_FUTURE_EVALUATIONS.md)
- **Watchlist:** External tools, standards, and protocols being monitored. → [WATCHLIST.md](../notes/WATCHLIST.md)
- **Private Streams (Local/Gitignored Only):** Optional local-only CRM or confidential notes live under `<PRIVATE_DIR>` and are registered in gitignored `cns/cns_local_streams.yaml` (or `.cns-local/cns_local_streams.yaml`).

## Next Authorized Action & Holds

- **Next Authorized Action:** `<exact next card or gate>`
- **Explicit Holds:** `<spend / external release / delete / push holds>`

## Rehydration Order

1. Project `AGENTS.md` and localized SwarmCNS Agent Rules (`cns/CNS_AGENT_RULES.md`).
2. This file (`CNS_HOME.md`).
3. Active epic `<EEE>_000_<XXX>_MASTER_ORCHESTRATION.md`, `_cns/STATE.md`, `_cns/generated/DAG.md`, active `_cns/work/<ID>.md`, linked `specs/`, and cited `_cns/DECISIONS.md` entries.

## SwarmCNS CLI Quick Reference

```bash
{{PYTHON_BIN}} cns/epic.py ready --epic <EPIC_DIR>
{{PYTHON_BIN}} cns/epic.py brief <CARD_ID> --epic <EPIC_DIR>
{{PYTHON_BIN}} cns/epic.py checkpoint --epic <EPIC_DIR>
{{PYTHON_BIN}} eos/epic.py site serve --port 8765
```
