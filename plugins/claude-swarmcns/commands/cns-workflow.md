---
description: Execute the SwarmCNS workflow protocol for atomic card claims, verification receipts, and live board sync
---

Follow the SwarmCNS workflow protocol (`cns/CNS_AGENT_RULES.md`) for this repository or task: $ARGUMENTS

1. Rehydrate from `specs/CNS_HOME.md` and the owning epic's `_cns/STATE.md` and `_cns/DECISIONS.md` rather than relying on chat memory.
2. Claim cards atomically (`cns claim <CARD_ID> --agent <agent> --worktree <path>`) and stay strictly within `owns_paths`.
3. Verify changes with `cns verify <CARD_ID> -- <test_cmd>` before marking any card `done` or releasing a claim.
4. Keep live coordination on `.cns-board/` (`cns board post` / `cns board read`) and honor strict pre-push checks (`cns check-rules --strict`, `cns check-privacy --strict`, `cns stale --strict`).
