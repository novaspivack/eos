# SwarmCNS™ Agent Framework Integrations (`MCP 2025-06-18` + Isolated Worktrees)

Connect **LangGraph**, **CrewAI**, **Google ADK**, and **OpenAI Agents SDK** directly to **SwarmCNS** over `stdio` MCP (`~/.cns/bin/cns mcp serve --profile core|readonly`) and Autopilot isolated worktree runners — with zero core dependencies.

## Table of Contents

1. [Shared Architecture & Security Contracts](#1-shared-architecture--security-contracts)
2. [Framework Adapters](#2-framework-adapters)
3. [Autopilot Isolated Worktree Runner](#3-autopilot-isolated-worktree-runner)

---

## 1. Shared Architecture & Security Contracts

Every adapter in this directory follows the same five SwarmCNS execution invariants:

| Invariant | How Adapters Enforce It |
| :--- | :--- |
| **Least-Privilege MCP Profiles** | Builders run with `--profile core` (20 tools); researchers, planners, and auditors run with `--profile readonly`. Human-only escapes remain unconditionally `deny_human_only`. |
| **`MCP 2025-06-18` Annotations & `structuredContent`** | Tool routers inspect `annotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`, `effect_class`) and parse `result["structuredContent"]` directly. |
| **`Writer != Auditor` Separation** | Builder and auditor/reviewer sessions use distinct `--agent` handles (for example, `crewai-builder` vs `crewai-auditor`). |
| **`needs_human` Escalation** | When `outcome_state == "needs_human"` (or `"refused"` / `awaiting_human`), workers halt/interrupt cleanly instead of retrying or bypassing gates. |
| **`PRIV-06` & `<untrusted_*>` Fencing** | Recall/overview calls pass `exclude_private=True` by default, and `<untrusted_*>` fenced payloads are treated strictly as inert data. |

Generate a starter MCP config block for any external runtime:

```sh
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile core --client generic --agent framework-worker
```

```sh
~/.cns/bin/cns mcp config --repo /path/to/your-repo --profile readonly --client generic --agent framework-auditor
```

[↑ Back to Top](#table-of-contents)

---

## 2. Framework Adapters

| Framework | Adapter File | Highlighted Pattern |
| :--- | :--- | :--- |
| **LangGraph** | [`langgraph/swarmcns_langgraph_worker.py`](langgraph/swarmcns_langgraph_worker.py) | `MultiServerMCPClient` (`langchain-mcp-adapters`), `structuredContent` parsing, and `langgraph.types.interrupt()` when `outcome_state == "needs_human"`. |
| **CrewAI** | [`crewai/swarmcns_crewai_worker.py`](crewai/swarmcns_crewai_worker.py) | `MCPServerAdapter` dual-role pattern: `readonly` researcher/auditor (`--agent crewai-auditor`) paired with `core` builder (`--agent crewai-builder`). |
| **Google ADK** | [`google_adk/swarmcns_adk_worker.py`](google_adk/swarmcns_adk_worker.py) | `MCPToolset` + `StdioServerParameters` reading `2025-06-18` `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `effect_class`) and `structuredContent`. |
| **OpenAI Agents SDK** | [`openai_agents/swarmcns_openai_worker.py`](openai_agents/swarmcns_openai_worker.py) | `MCPServerStdio` + `tool_filter` enforcing least-privilege profile allowlists, `HUMAN_ONLY_ESCAPE` exclusion, and distinct auditor handle. |

Install optional framework dependencies only in your external worker environment (never inside SwarmCNS core):

```sh
pip install langgraph langchain-mcp-adapters
```

```sh
pip install crewai crewai-tools mcp
```

```sh
pip install google-adk mcp
```

```sh
pip install openai-agents mcp
```

[↑ Back to Top](#table-of-contents)

---

## 3. Autopilot Isolated Worktree Runner

Use [`autopilot_worktree_runner_example.py`](autopilot_worktree_runner_example.py) to execute any external framework worker inside an isolated linked Git worktree with fail-closed environment scrubbing and `cns verify` receipt capture:

```sh
python3 examples/integrations/agent-frameworks/autopilot_worktree_runner_example.py \
  --worktree /path/to/repo-wt-S1-01 \
  --epic specs/EPIC_001_APP \
  --card S1-01 \
  --agent langgraph-worker \
  -- python3 examples/integrations/agent-frameworks/langgraph/swarmcns_langgraph_worker.py
```

The wrapper refuses primary checkouts when isolation is required, strips sensitive host credentials (`AWS_*`, `GITHUB_*`, `OPENAI_*`, `ANTHROPIC_*`, `GEMINI_*`, `*_TOKEN`, `*_KEY`, `*_SECRET`, `DOCKER_HOST`, `SSH_AUTH_SOCK`) before launching the subprocess (`shell=False`), and captures `cns verify <card> --epic <epic> --json` output into a structured receipt summary.

[↑ Back to Top](#table-of-contents)
