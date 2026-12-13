---
description: Preview and apply opt-in composable & bounded-recursive SwarmCNS workflows (combining objectives, teams, panels, blueprints, and loops).
license: Apache-2.0
---

# /cns-flow — Composable & Bounded-Recursive SwarmCNS Workflows

Workflow slug, topic, or options (optional): `$ARGUMENTS`

*(100% opt-in — never required in lightweight/simple SwarmCNS mode; substitute `framework/epic.py` inside the SwarmCNS source repo.)*

1. **Discover & preview (`$0`, read-only):**
   ```sh
   python3 cns/epic.py workflow list
   python3 cns/epic.py workflow plan <workflow-slug> --var topic="<topic>"
   ```
   Starter workflows: `research-to-spec`, `full-sdlc-delivery`, `iterative-refinement-loop`, `design-to-delivery`. Optional named teams (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`): `python3 cns/epic.py teams list`.
2. **Apply atomically under `epic_lock` (cycle-checked, bounded depth/cards/loops):**
   ```sh
   python3 cns/epic.py workflow apply <workflow-slug> --epic <EPIC_DIR> --var topic="<topic>" --dry-run
   python3 cns/epic.py workflow apply <workflow-slug> --epic <EPIC_DIR> --var topic="<topic>"
   ```
