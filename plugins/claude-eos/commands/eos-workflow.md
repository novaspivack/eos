---
description: Execute the EOS (Epic Operating System) workflow protocol for atomic card claims, verification receipts, and live board sync
---

Follow the EOS workflow protocol (`eos/EOS_AGENT_RULES.md`) for this repository or task: $ARGUMENTS

1. Rehydrate from `specs/EOS_HOME.md` and the owning epic's `_eos/STATE.md` and `_eos/DECISIONS.md` rather than relying on chat memory.
2. Claim cards atomically (`eos claim <CARD_ID> --agent <agent> --worktree <path>`) and stay strictly within `owns_paths`.
3. Verify changes with `eos verify <CARD_ID> -- <test_cmd>` before marking any card `done` or releasing a claim.
4. Keep live coordination on `.eos-board/` (`eos board post` / `eos board read`) and honor strict pre-push checks (`eos check-rules --strict`, `eos check-privacy --strict`, `eos stale --strict`).
