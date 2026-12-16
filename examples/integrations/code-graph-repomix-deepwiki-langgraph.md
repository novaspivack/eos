# Repomix, DeepWiki & LangGraph — SwarmCNS™ Recall & Read-Only MCP Recipes

Pair **Repomix**, **DeepWiki**, and **LangGraph** with **SwarmCNS** hybrid FTS5 recall (`cns recall` / `cns_recall_related`), privacy-filtered read-only MCP resources (`cns://decisions`, `cns://active-scope`, `cns://proof-packets`), and SHA-256 snapshots — with zero private stream leaks and zero runtime dependencies.

## Table of Contents

1. [Read-Only Context & Recall Architecture](#1-read-only-context--recall-architecture)
2. [Repomix Scoped Context Packs + `cns recall`](#2-repomix-scoped-context-packs--eos-recall)
3. [DeepWiki Decision-Grounded Architecture + `cns snapshot`](#3-deepwiki-decision-grounded-architecture--eos-snapshot)
4. [LangGraph Stateful Read-Only MCP + Recall Nodes](#4-langgraph-stateful-read-only-mcp--recall-nodes)
5. [Dual-Table FTS5 Privacy & Security Guarantees](#5-dual-table-fts5-privacy--security-guarantees)

---

## 1. Read-Only Context & Recall Architecture

Use SwarmCNS's `readonly` MCP profile alongside `cns recall` and `cns snapshot` so external context packers and agent graphs inspect verified execution memory without holding write locks:

| Surface | Access Path | Privacy & Safety Guarantee |
| :--- | :--- | :--- |
| **`cns recall`** | CLI (`epic.py recall "<query>"`) | Dual-table FTS5 (`fts_public` / `fts_private`) with pre-BFS private vertex/edge stripping. |
| **`cns_recall_related`** | MCP tool (`tier="read"`) | Enforces `evaluate_mcp_resource_gate()` and wraps non-local hits in `<untrusted_recall_hit>`. |
| **`cns://decisions`** | MCP resource | Excludes private streams and scrubs host paths (`filter_private` enforced in `readonly` / `multi_user`). |
| **`cns://active-scope`** | MCP resource | Exposes only repo-relative `worktree`, `branch`, `owns_paths`, and `.cns-board/` reservations. |
| **`cns://proof-packets`** | MCP resource | Reports card verification receipts and PR proof readiness without private cards. |

Generate a read-only `stdio` MCP config block once for any external bridge:

```sh
# Print a read-only stdio MCP config pointing at ~/.cns/bin/cns
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile readonly --client generic --agent context-bridge
```

[↑ Back to Top](#table-of-contents)

---

## 2. Repomix Scoped Context Packs + `cns recall`

Combine `cns recall` (or `cns://active-scope`) with **Repomix** so coding agents pack only relevant modules and pin deterministic SHA-256 context bundles to the active card:

```sh
# 1. Query hybrid anchor-and-bridge recall before packing files (keeps private streams excluded)
python3 cns/epic.py recall "auth token rotation" --exclude-private --json

# 2. Pack only the module paths owned by the active card
npx repomix --include "app/auth/**,tests/test_auth.py" --output /tmp/repomix-auth.xml

# 3. Pin the packed bundle as SHA-256 snapshot evidence on S1-01
python3 cns/epic.py snapshot repomix-auth --epic specs/EPIC_001_APP --from-file /tmp/repomix-auth.xml --source repomix --card S1-01
```

[↑ Back to Top](#table-of-contents)

---

## 3. DeepWiki Decision-Grounded Architecture + `cns snapshot`

Ground **DeepWiki** documentation and Q&A in SwarmCNS's standing architectural decisions and hybrid bridge memory so wikis reflect real verified invariants instead of stale comments:

```sh
# 1. Inspect standing decisions and bridge relationships for a subsystem
python3 cns/epic.py recall "storage schema invariant" --no-decay --exclude-private --json

# 2. Pin an exported DeepWiki architecture summary as Markdown snapshot evidence
python3 cns/epic.py snapshot deepwiki-arch --epic specs/EPIC_001_APP --from-file /tmp/deepwiki-architecture.md --format md --source deepwiki
```

See [Code-Graph, Context-Pack & Agent-Graph Bridges](code-graph-cns-bridges.md) for the companion Agent Beacon recipe and full MCP resource payload details.

[↑ Back to Top](#table-of-contents)

---

## 4. LangGraph Stateful Read-Only MCP + Recall Nodes

Connect **LangGraph** planning or review graphs to SwarmCNS over `stdio` MCP (`--profile readonly`) so each graph state loads live decisions, active file scope, proof readiness, and FTS5 recall hits at node entry:

```python
import json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def fetch_eos_recall_and_scope(repo_path: str, query: str) -> dict[str, object]:
    """Load privacy-filtered SwarmCNS recall hits, decisions, and active scope for a LangGraph node."""
    params = StdioServerParameters(
        command="cns",
        args=["--repo", repo_path, "mcp", "serve", "--profile", "readonly", "--agent", "langgraph-reader"],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            decisions = await session.read_resource("cns://decisions")
            scope = await session.read_resource("cns://active-scope")
            proofs = await session.read_resource("cns://proof-packets")
            recall = await session.call_tool(
                "cns_recall_related",
                {"query": query, "exclude_private": True, "limit": 8},
            )
            return {
                "decisions": json.loads(decisions.contents[0].text),
                "active_scope": json.loads(scope.contents[0].text),
                "proof_packets": json.loads(proofs.contents[0].text),
                "recall": json.loads(recall.content[0].text),
            }
```

Pin LangGraph planning or audit outputs into the epic snapshot directory when an immutable SHA-256 record is helpful:

```sh
# Pin a LangGraph summary JSON into <epic>/evidence/snapshots/
python3 cns/epic.py snapshot langgraph-summary --epic specs/EPIC_001_APP --from-file /tmp/langgraph-summary.json --format json --source langgraph --card S1-01
```

[↑ Back to Top](#table-of-contents)

---

## 5. Dual-Table FTS5 Privacy & Security Guarantees

- **Partitioned FTS5 index:** `.cns-local/recall_index.sqlite` (`0o600`, strictly gitignored and never embedded in static Dashboard builds) separates `fts_public` and `fts_private` so `exclude_private=True` queries never touch private terms or distort BM25 IDF scores.
- **Pre-BFS bridge stripping:** Private vertices and edges are removed before constructing the 2-hop bridge adjacency graph, preventing `public -> private -> public` transitive leaks.
- **Read-only enforcement:** Under `--profile readonly`, all write tools (`cos_write`, `execution_claim`) return `deny_profile`, and human-only escapes remain `deny_human_only`.

[↑ Back to Top](#table-of-contents)
