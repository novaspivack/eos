"""Idiomatic LangGraph + langchain-mcp-adapters worker adapter for SwarmCNS (MCP 2025-06-18).

Zero side effects on import and zero hard runtime dependency on third-party SDKs
when importing helper utilities for offline verification.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, TypedDict

DEFAULT_CNS_BIN = "~/.cns/bin/cns"
DEFAULT_PROFILE = "core"
UNTRUSTED_FENCE_TAGS: tuple[str, ...] = (
    "<untrusted_intake>",
    "<untrusted_recall_hit>",
    "<untrusted_peer_meta>",
    "<untrusted_card_body>",
)


class SwarmCnsWorkerState(TypedDict, total=False):
    """Typed LangGraph state for a single SwarmCNS card execution turn."""

    repo_root: str
    epic_id: str
    card_id: str
    agent_handle: str
    profile: str
    exclude_private: bool
    mcp_result: dict[str, Any]
    outcome_state: str
    needs_human: bool
    human_decision: Any
    untrusted_fenced_inputs: list[str]


def build_langgraph_mcp_server_config(
    repo_root: str | Path,
    *,
    agent_handle: str = "langgraph-builder",
    profile: str = DEFAULT_PROFILE,
    cns_bin: str = DEFAULT_CNS_BIN,
) -> dict[str, dict[str, Any]]:
    """Build ``MultiServerMCPClient`` stdio configuration targeting ``~/.cns/bin/cns``."""
    clean_agent = str(agent_handle or "").strip() or "langgraph-builder"
    if profile not in ("readonly", "core"):
        raise ValueError(f"LangGraph worker profile must be 'readonly' or 'core' (got {profile!r})")
    resolved_bin = str(Path(cns_bin).expanduser()) if cns_bin.startswith("~") else cns_bin
    return {
        "swarmcns": {
            "transport": "stdio",
            "command": resolved_bin,
            "args": [
                "--repo",
                str(Path(repo_root).expanduser().resolve()),
                "mcp",
                "serve",
                "--profile",
                profile,
                "--agent",
                clean_agent,
            ],
        }
    }


def extract_structured_content(mcp_response: Mapping[str, Any]) -> dict[str, Any]:
    """Extract MCP ``2025-06-18`` ``structuredContent`` with JSON text fallback."""
    sc = mcp_response.get("structuredContent")
    if isinstance(sc, Mapping):
        return dict(sc)
    content = mcp_response.get("content")
    if isinstance(content, list) and content:
        first = content[0]
        if isinstance(first, Mapping) and isinstance(first.get("text"), str):
            try:
                parsed = json.loads(first["text"])
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                return {"raw_text": first["text"]}
    return {}


def inspect_outcome_for_human_gate(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Determine whether an MCP tool payload requires LangGraph ``interrupt()`` escalation."""
    outcome = str(payload.get("outcome_state") or "unknown").strip().lower()
    needs_human = outcome == "needs_human" or bool(payload.get("needs_human")) or bool(payload.get("awaiting"))
    refused = outcome == "refused"
    return {
        "outcome_state": outcome,
        "needs_human": needs_human,
        "refused": refused,
        "reason": str(payload.get("message") or payload.get("question") or payload.get("reason") or ""),
    }


def sanitize_untrusted_payload_preview(text: str) -> str:
    """Wrap or preserve ``<untrusted_*>`` intake fencing so prompt text stays strictly non-authoritative."""
    raw = str(text or "")
    if any(tag in raw for tag in UNTRUSTED_FENCE_TAGS):
        return raw
    return f"<untrusted_intake>\n{raw}\n</untrusted_intake>"


def build_swarmcns_langgraph_workflow(
    repo_root: str | Path,
    *,
    agent_handle: str = "langgraph-builder",
    auditor_handle: str = "langgraph-auditor",
    profile: str = "core",
    cns_bin: str = DEFAULT_CNS_BIN,
) -> Any:
    """Compile an idiomatic LangGraph ``StateGraph`` wired to SwarmCNS via ``langchain-mcp-adapters``.

    Enforces ``Writer != Auditor`` distinct handles, ``PRIV-06`` (``exclude_private=True``),
    MCP ``2025-06-18`` ``structuredContent`` parsing, and ``interrupt()`` on ``needs_human``.
    """
    if str(agent_handle).strip() == str(auditor_handle).strip():
        raise ValueError("Writer != Auditor invariant requires distinct agent_handle and auditor_handle")

    from langchain_mcp_adapters.client import MultiServerMCPClient  # type: ignore[import-not-found]
    from langgraph.checkpoint.memory import MemorySaver  # type: ignore[import-not-found]
    from langgraph.graph import END, START, StateGraph  # type: ignore[import-not-found]
    from langgraph.types import interrupt  # type: ignore[import-not-found]

    server_cfg = build_langgraph_mcp_server_config(
        repo_root,
        agent_handle=agent_handle,
        profile=profile,
        cns_bin=cns_bin,
    )

    async def load_context_node(state: SwarmCnsWorkerState) -> SwarmCnsWorkerState:
        client = MultiServerMCPClient(server_cfg)
        tools = await client.get_tools()
        by_name = {t.name: t for t in tools}
        recall_tool = by_name["cns_recall_related"]
        raw_res = await recall_tool.ainvoke(
            {"query": state.get("card_id", ""), "exclude_private": state.get("exclude_private", True), "limit": 5}
        )
        parsed = extract_structured_content(raw_res) if isinstance(raw_res, Mapping) else {"raw": raw_res}
        gate_info = inspect_outcome_for_human_gate(parsed)
        return {
            **state,
            "mcp_result": parsed,
            "outcome_state": gate_info["outcome_state"],
            "needs_human": gate_info["needs_human"],
        }

    def human_escalation_node(state: SwarmCnsWorkerState) -> SwarmCnsWorkerState:
        payload = state.get("mcp_result") or {}
        if state.get("outcome_state") == "needs_human" or state.get("needs_human"):
            decision = interrupt(
                {
                    "type": "swarmcns_needs_human",
                    "card_id": state.get("card_id"),
                    "outcome_state": state.get("outcome_state"),
                    "details": payload,
                }
            )
            return {**state, "human_decision": decision}
        return state

    def route_after_mcp(state: SwarmCnsWorkerState) -> str:
        if state.get("outcome_state") == "needs_human" or state.get("needs_human"):
            return "human_escalation"
        return END

    graph = StateGraph(SwarmCnsWorkerState)
    graph.add_node("load_context", load_context_node)
    graph.add_node("human_escalation", human_escalation_node)
    graph.add_edge(START, "load_context")
    graph.add_conditional_edges("load_context", route_after_mcp, {"human_escalation": "human_escalation", END: END})
    graph.add_edge("human_escalation", END)
    return graph.compile(checkpointer=MemorySaver())


__all__ = [
    "DEFAULT_CNS_BIN",
    "DEFAULT_PROFILE",
    "SwarmCnsWorkerState",
    "build_langgraph_mcp_server_config",
    "build_swarmcns_langgraph_workflow",
    "extract_structured_content",
    "inspect_outcome_for_human_gate",
    "sanitize_untrusted_payload_preview",
]
