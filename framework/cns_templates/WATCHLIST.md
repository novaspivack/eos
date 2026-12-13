# External Standards, Tools & Tech Watchlist

**Status:** Living Watchlist  
**Cross-Links:** Deferred Ideas Backlog (`EPIC_<EEE>_IDE`)

A single scannable home for external protocols, libraries, tools, startups, and infrastructure technologies we monitor — recording what they do, our native overlap, what to borrow vs. ignore, and the exact trigger that justifies deeper evaluation.

*(This Markdown table is indexed natively as a `markdown_table` stream in the EOS Dashboard via `eos/epic.py site build|serve`.)*

---

## Active Watchlist

| Item | Category | URL / Repo | Status / Verdict | What We Already Own Natively | What to Borrow / Watch For | Trigger to Re-Evaluate | Linked Card / Spec |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Example Protocol** | Standard / Tool | https://example.org/ | **Watch** | Native implementation overview | Specific pattern worth borrowing | Concrete adoption or scale threshold | `IDE-01` |

---

## How to Maintain This Watchlist

1. Add a row above with an explicit verdict (`Watch`, `Selective Borrow`, `Interop Later`, `Deferred Evaluation`, or `Ignore`), native overlap, exact revisit trigger, and links.
2. Whenever an entry implies future engineering work, card a tagged `status: deferred` item in the Deferred Ideas Backlog (`EPIC_<EEE>_IDE`) and cross-link both records.
