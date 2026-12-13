---
name: cns-flow
description: Preview and apply opt-in composable & bounded-recursive SwarmCNS workflows (combining objectives, teams, panels, blueprints, and loops).
license: Apache-2.0
---

# /cns-flow — Composable & Bounded-Recursive SwarmCNS Workflows

Optional power tool for previewing and applying pure-YAML composable workflows (never required in lightweight/simple SwarmCNS mode).

## 1. Discover & Preview a Workflow (`$0`, Read-Only)

List built-in and repo-local composable workflows and blueprints (substitute `framework/epic.py` inside the SwarmCNS source repo):
```sh
python3 cns/epic.py workflow list
python3 cns/epic.py workflow plan <workflow-slug> --var topic="<topic>"
```

## 2. Built-In Starter Workflows & Named Teams (100% Opt-In)

- **`research-to-spec`:** Composes `breakthrough-discovery` -> `dialectical-panel` -> spec lock + `plan_gate`.
- **`full-sdlc-delivery`:** Composes `product-onramp` -> `rigorous-design-loop` -> hardened delivery + `docs_sync` + `qa_gate`.
- **`iterative-refinement-loop`:** Bounded `loop:` (`max_iterations: 3`, `evaluator-optimizer`, `on_stall: dialectical-panel`).
- **`design-to-delivery`:** Composes `design-direction-sprint` (precedent + IA audit, offline direction portfolio, owner pick, app-wide spine) -> `rigorous-design-loop` -> `cross-seam-hunt` -> owner delivery sign-off (`design_studio` team).
- **Named Teams:** Optionally pair workflows or steps with reusable rosters (`core_delivery`, `research_lab`, `product_discovery`, `program_governance`, `design_studio`) via `python3 cns/epic.py teams list`.

## 3. Apply Atomically Under `epic_lock`

Dry-run first, then apply to materialize compliant DAG-wired cards:
```sh
python3 cns/epic.py workflow apply <workflow-slug> --epic <EPIC_DIR> --var topic="<topic>" --dry-run
python3 cns/epic.py workflow apply <workflow-slug> --epic <EPIC_DIR> --var topic="<topic>"
```
Every nested `include_workflow:` is cycle-checked and bounded (`max_depth <= 6`, `<= 40` cards, `loop.max_iterations <= 10`).
