# <EPIC_ID> — Lightweight Founder CRM & Relationships Index

**Epic ID:** `<EPIC_ID>` | **Kind:** `Hybrid CRM & Watchlist Ledger` (`stage: CRM` / `WCH`)  
**Visibility:** Keep sensitive outreach, investor notes, and personal logs in a gitignored directory (e.g., `internal/founder-private/CRM/<EPIC_ID>/`) when the repository has external or private-repo collaborators.

---

## Active Pipeline (Scannable Index)

*(Authoritative per-entity state, `last_touch`, `next_due`, `awaiting`, `related`, and append-only conversation `History` live in `_eos/work/<ID>.md`. Run `epic.py ledger --epic <PATH>` for a live due-date-sorted summary.)*

| Card ID | Person / Org | Type | Pipeline Stage | Last Touch | Next Action & Due | Related Epics / Ideas / Dossiers |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `<CRM-01>` | `<Name — Org>` | `partner` | `awaiting_reply` | `YYYY-MM-DD` | `<Next step>` (`YYYY-MM-DD`) | `<EPIC_XXX/SXX-01>` |

---

## Operating Conventions

1. **One card per tracked person, company, investor, vendor, or competitor (`CRM-XX` or `WCH-XX`):**
   - Use `stage: CRM` (active outreach/relationships) or `stage: WCH` (competitors/vendors/tools watched without active outreach). Both are standing EOS ledger stages excluded from engineering `ready` queues.
   - Keep structured YAML front matter current: `entity_type`, `contact`, `org`, `account`, `pipeline_stage`, `last_touch`, `next_due`, `awaiting` + `question`, `tags`, `related`, and `external_refs`.
2. **Append-only touchpoint log:** Record every call, email sent/received, benchmark, and decision in the card's `## History` section; put deep call notes or technical comparisons in a linked `.md` dossier (`spec: [...]`).
3. **Cross-linking (`related: [...]`):** Link CRM cards directly to engineering epics, deferred ideas (`IDE-XX` / `EPIC_049_IDE`), and watchlist items so any new chat sees the full web of context immediately.
4. **Chat Handoffs & Timers:** Record all active scheduled watches/crons in `_eos/AUTOMATIONS.md` so moving to a fresh chat never drops or duplicates recurring watches.

---

## Quick Queries

```bash
python eos/epic.py ledger --epic <PATH>
python eos/epic.py ledger --epic <PATH> --awaiting-only
python eos/epic.py ledger --epic <PATH> --entity-type vendor
python eos/epic.py ledger --epic <PATH> --related EPIC_048_GRF
python eos/epic.py checkpoint --epic <PATH>
```
