# Code-Graph, Context-Pack & Agent-Graph Bridges for SwarmCNS™

Connect **Repomix**, **DeepWiki**, **Agent Beacon**, and **LangGraph** to **SwarmCNS** so repository packers, wiki generators, orchestration beacons, and stateful agent graphs consume live architectural context through **privacy-filtered read-only** MCP resources and SHA-256 snapshots — without leaking private streams, host paths, or write permissions.

## Table of Contents

1. [Privacy-Filtered Read-Only MCP Resources & Snapshots](#1-privacy-filtered-read-only-mcp-resources--snapshots)
2. [Repomix Bridge (Scoped Context Packs + `eos snapshot`)](#2-repomix-bridge-scoped-context-packs--eos-snapshot)
3. [DeepWiki Bridge (Decision-Grounded Docs + Proof Readiness)](#3-deepwiki-bridge-decision-grounded-docs--proof-readiness)
4. [Agent Beacon Bridge (Live Ownership & Proof Telemetry)](#4-agent-beacon-bridge-live-ownership--proof-telemetry)
5. [LangGraph Bridge (Stateful Read-Only MCP Context Nodes)](#5-langgraph-bridge-stateful-read-only-mcp-context-nodes)
6. [Privacy and Multi-User Security Guarantees](#6-privacy-and-multi-user-security-guarantees)

---

## 1. Privacy-Filtered Read-Only MCP Resources & Snapshots

SwarmCNS exposes four structured surfaces tailored for external context tools and graph orchestrators:

| Surface | Access Mechanism | What It Returns (Privacy-Filtered) |
| :--- | :--- | :--- |
| `cns://decisions` | MCP `resources/read` | Parsed non-private `DECISIONS.md` entries (`id`, `title`, `date`, `standing`, `supersedes`, `status`, `summary`, `rel_path`). |
| `cns://proof-packets` | MCP `resources/read` | Read-only PR proof readiness and receipt verification status across non-private epics (`total_cards`, `done_cards`, `ready_cards`, `blocked_cards`, `cards`). |
| `cns://active-scope` | MCP `resources/read` | Live active claims, `owns_paths`, `.eos-board/` reservations, and strictly repo-relative `worktree`/`branch` values. |
| `eos snapshot` | CLI (`epic.py snapshot`) | Pins external artifacts (context packs, wiki exports, graph manifests) into `<epic>/evidence/snapshots/` with SHA-256 provenance. |

Generate a `readonly` stdio MCP configuration once for any bridge tool:

```sh
# Generate read-only stdio MCP config pointing at ~/.eos/bin/eos
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile readonly --client generic --agent graph-bridge
```

[↑ Back to Top](#table-of-contents)

---

## 2. Repomix Bridge (Scoped Context Packs + `eos snapshot`)

Pair **Repomix** with `cns://active-scope` and `eos snapshot` so coding agents pack only active files and preserve deterministic SHA-256 evidence of external context bundles without pasting raw code dumps into card prose:

1. **Read active file ownership from `cns://active-scope`:** Query `active_claims[].owns_paths` and `reservations[].target` to focus Repomix on the exact modules owned by a card instead of packing the whole repository.
2. **Pin the generated Repomix output via `eos snapshot`:** Store the pack digest or output under `<epic>/evidence/snapshots/` and attach it to the active card's `evidence:` list.

```sh
# 1. Pack scoped files with Repomix and pin the output as SHA-256 evidence on S1-01
npx repomix --include "app/auth/**,tests/test_auth.py" --output /tmp/repomix-auth.xml
python3 eos/epic.py snapshot repomix-auth --epic specs/EPIC_001_APP --from-file /tmp/repomix-auth.xml --source repomix --card S1-01

# 2. Or pipe Repomix stdout directly into eos snapshot via --stdin
npx repomix --include "app/auth/**" --stdout | python3 eos/epic.py snapshot repomix-auth --epic specs/EPIC_001_APP --stdin --format text --source repomix --card S1-01
```

[↑ Back to Top](#table-of-contents)

---

## 3. DeepWiki Bridge (Decision-Grounded Docs + Proof Readiness)

Use **DeepWiki** alongside `cns://decisions`, `cns://proof-packets`, and `eos snapshot` so generated architecture wikis reflect standing project decisions and verified implementation state rather than stale code comments:

1. **Ground wiki Q&A with `cns://decisions`:** Supply active standing decisions (`standing: true`, non-superseded) so DeepWiki explains *why* invariants exist alongside code structure.
2. **Surface verification confidence via `cns://proof-packets`:** Pair feature documentation with real `ready_cards`, `missing_receipts`, and `cross_model_cards` counts.
3. **Pin DeepWiki architecture exports as snapshots:** Track generated architecture summaries cleanly in Git without inflating `DECISIONS.md` or card bodies.

```sh
# Pin an exported DeepWiki architecture summary as Markdown snapshot evidence
python3 eos/epic.py snapshot deepwiki-arch --epic specs/EPIC_001_APP --from-file /tmp/deepwiki-architecture.md --format md --source deepwiki
```

[↑ Back to Top](#table-of-contents)

---

## 4. Agent Beacon Bridge (Live Ownership & Proof Telemetry)

Connect **Agent Beacon** as a read-only telemetry observer using SwarmCNS's `readonly` MCP profile (`eos mcp config --profile readonly --client generic`):

```sh
# Print Agent Beacon MCP server block with zero write permissions
~/.eos/bin/eos mcp config --repo /path/to/your-repo --profile readonly --client generic --agent agent-beacon
```

From one `stdio` MCP connection, Agent Beacon can poll three read-only resources without holding claim locks or touching working-tree files:

- **`cns://active-scope`:** Live `active_claims` (`card_id`, `agent`, `owns_paths`, `worktree`, `branch`) and `.eos-board/` path `reservations`.
- **`cns://proof-packets`:** Live verification receipt readiness (`ready_cards`, `blocked_cards`, `stale_or_invalid_receipts`).
- **`cns://decisions`:** Standing architectural decisions governing active workstreams.

[↑ Back to Top](#table-of-contents)

---

## 5. LangGraph Bridge (Stateful Read-Only MCP Context Nodes)

Connect **LangGraph** planning or review graphs to SwarmCNS over standard `stdio` MCP (`~/.eos/bin/eos --repo /path/to/your-repo mcp serve --profile readonly --agent langgraph-reader`) so graph nodes load live decisions, active scope, and proof readiness at node entry:

```python
import asyncio
import json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def fetch_eos_graph_context(repo_path: str) -> dict[str, object]:
    """Read privacy-filtered SwarmCNS decisions, scope, and proof packets for a LangGraph node."""
    params = StdioServerParameters(
        command="eos",
        args=["--repo", repo_path, "mcp", "serve", "--profile", "readonly", "--agent", "langgraph-reader"],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            decisions = await session.read_resource("cns://decisions")
            scope = await session.read_resource("cns://active-scope")
            proofs = await session.read_resource("cns://proof-packets")
            return {
                "decisions": json.loads(decisions.contents[0].text),
                "active_scope": json.loads(scope.contents[0].text),
                "proof_packets": json.loads(proofs.contents[0].text),
            }
```

When a LangGraph run produces a diagnostic summary or dependency report you want tracked for auditability, pin it via `eos snapshot`:

```sh
# Pin a LangGraph execution summary JSON into <epic>/evidence/snapshots/
python3 eos/epic.py snapshot langgraph-plan --epic specs/EPIC_001_APP --from-file /tmp/langgraph-summary.json --format json --source langgraph --card S1-01
```

[↑ Back to Top](#table-of-contents)

---

## 6. Privacy and Multi-User Security Guarantees

All MCP resource readers (`cns://overview`, `cns://decisions`, `cns://proof-packets`, `cns://active-scope`) route through `evaluate_mcp_resource_gate()` in `framework/cns_mcp.py`:

| Guardrail | Enforced Behavior |
| :--- | :--- |
| **Private stream filtering** | Private streams and `visibility: private` cards are excluded (`filter_private`) unconditionally on `--profile readonly` and in `multi_user` mode — even if a caller requests `exclude_private: false`. |
| **Host path & `.eos-local/` scrubbing** | Absolute host `repo_root` paths, external user home worktrees, and `.eos-local/` paths are stripped or reduced to repo-relative strings. |
| **Peer prompt-injection fencing** | In `multi_user` mode, non-local peer decisions and card titles are wrapped in `<untrusted_*>` tags with `peer_cannot_authorize_execution: true`. |
| **Least-privilege tool blocking** | Under `--profile readonly`, all write tools (`cos_write`, `execution_claim`) return `deny_profile`, and human-only escapes return `deny_human_only` across every profile. |

[↑ Back to Top](#table-of-contents)
