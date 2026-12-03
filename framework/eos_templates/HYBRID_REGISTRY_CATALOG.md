# EPIC_<EEE>_<XXX> — <Registry Title> (Hybrid Registry Backlog)

**Epic ID:** `EPIC_<EEE>_<XXX>` | **Kind:** `Deferred Ideas Backlog` *(or `Structured Notes Registry`)*  
**Status:** `DEFERRED / LIVING REGISTRY` *(Do NOT execute cards autonomously — promote approved items into active build epics via `status: moved` + `moved_to`.)*

---

## Master Catalog (Scannable Index)

*(Live state for every carded entry lives in `_eos/work/<ID>.md` and `_eos/generated/DAG.md`; this table provides fast human scanning, tag lookup, revisit triggers, and promotion pointers.)*

| Card ID | Item | Primary Tags | Trigger / Topic | Promoted / Target | Detailed Spec / Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `<ID>` | `<Short title and 1-line summary>` | `idea`, `deferred`, `<domain-tag>` | `<Condition to revisit or topic>` | `—` *(deferred)* | `<Relative link or URL>` |

---

## Promotion & Sync Protocol (Zero Drift)

- **Capture (`"add this idea"` / `"remember this idea"` / `"card this idea"` — or structured note):** Add a compact `status: deferred`, `stage: D` card in `_eos/work/<ID>.md` with searchable YAML `tags: [...]` and a concrete revisit trigger (or topic), add its row above, and optionally link a detailed spec/note file. Tiny 1-line sparks may start in the Quick-Capture Parking Lot below.
- **Promote when approved (same turn):**
  1. Create the target epic, spec, and/or card in the active workspace (citing the originating registry card ID and decision ID).
  2. Close the registry card with native EOS `moved` (`epic.py status <ID> moved --moved-to <TARGET_EPIC>/<TARGET_CARD> --epic <REGISTRY_EPIC>`) — never delete it.
  3. Update the row's **`Promoted / Target`** column above with clickable links to the new epic, card, and/or spec, and run `epic.py checkpoint` on this registry epic.
- **Reject / retire:** Mark the card `status: dropped` with rationale in `History` / `_eos/DECISIONS.md` and set **`Promoted / Target`** to `Dropped (D-YYYYMMDD-NN)`.

---

## Quick-Capture Parking Lot (Uncarded 1-Line Sparks)

| Date | Spark | Tags | Notes / Link |
| :--- | :--- | :--- | :--- |
| *(empty)* | — | — | — |

---

## Search by Tag

```bash
grep -rn "<tag>" <path-to-registry-epic>/
grep -rn "^tags:" <path-to-registry-epic>/_eos/work/
```
