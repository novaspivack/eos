#!/usr/bin/env python3
"""Deterministic synthetic showcase generator for the EOS Dashboard & CLI.

Generates the 100% synthetic **Meridian** (Distributed AI Workflow & Agent
Orchestration Engine) showcase under ``examples/showcase-demo/``:
  - 4 streams (Active & Completed Epics, Reliability & Bug Triage,
    Partner & Ecosystem CRM, Deferred Ideas Backlog)
  - 16 epics (EPIC_001_COR .. EPIC_016_OBS)
  - ~152 work cards covering every EOS state, first-class Bugs (P0-P2),
    multi-IDE claimed locks, awaiting-owner blockers, CRM follow-ups,
    and promoted/deferred ideas
  - 42+ append-only Decisions with standing rulings and supersedes chains
  - Rich Master Orchestration + child Markdown specs and verified local
    evidence files so `epic.py stale --strict` passes with 0 stale items
  - ~370-410 Knowledge Graph nodes with dense intra- and cross-epic links

Usage:
    python3 examples/showcase-demo/generate_demo.py
    python3 examples/showcase-demo/generate_demo.py --as-of 2026-12-03
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

DEMO_ROOT = Path(__file__).resolve().parent
EOS_REPO_ROOT = DEMO_ROOT.parents[1]
FRAMEWORK_DIR = EOS_REPO_ROOT / "framework"

if str(FRAMEWORK_DIR) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK_DIR))


REPO_CONFIG_YAML = """repo_id: meridian
approval_authority: Project Owner
epic_id:
  pattern: ^EPIC_(?P<num>\\d+)_(?P<suffix>[A-Z0-9]{3})$
  allow_lowercase_folder: false
  logical_id_map: {}
push_policy: no_push
worktree:
  enabled: false
validate:
  worktree_check: false
  plugins: []
render:
  plugins: []
brief:
  footer_template: portable
tool_path: framework/epic.py
board:
  seed_file: eos/demo_board.json
site:
  title: Meridian — Distributed Agent Engine
  auto_discover: false
streams:
  - id: epics
    title: Active & Completed Epics
    kind: epics_dir
    category: epics
    color: "#2563eb"
    path: specs/epics
    description: Core architecture, scheduler, storage, SDKs, federation, and observability v2 epics.
  - id: bugs
    title: Reliability & Bug Triage
    kind: epic_stream
    category: watchlist
    color: "#dc2626"
    path: specs/reliability/EPIC_013_REL
    description: First-class P0–P2 bug triage, chaos resilience runs, and post-incident hardening.
  - id: crm
    title: Partner & Ecosystem CRM
    kind: epic_stream
    category: crm
    color: "#0d9488"
    path: specs/crm/EPIC_014_CRM
    description: Fictional cloud, telemetry, and design-partner outreach ledger with follow-up dates.
  - id: ideas
    title: Deferred Ideas Backlog
    kind: epic_stream
    category: ideas
    color: "#9333ea"
    path: specs/deferred/EPIC_015_IDE
    description: Tagged post-milestone proposals, research spikes, and promoted-idea pointers.
"""


DEMO_README = """# Meridian — EOS Showcase Demo

This directory contains a 100% synthetic, large-scale **Epic Operating System (EOS)**
demonstration for **Meridian**, a fictional open-source distributed AI workflow &
agent orchestration engine (`meridian-oss.example`).

All organizations, contacts, agent sessions, metrics, and roadmap items are invented.
Nothing in `examples/` is ever copied into target repositories by `scripts/install.py`.

## Launch the Live Dashboard Locally

From the root of the `eos` repository:

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

To explore the writable local Human Control Plane (with claimed-card immutability locks):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --writable --port 8766
```

## Verify Zero Stale Evidence

```sh
python3 framework/epic.py stale --strict --repo examples/showcase-demo
```

## Deterministically Regenerate

```sh
python3 examples/showcase-demo/generate_demo.py --as-of 2026-12-03
```
"""


HISTORICAL_EPICS: list[dict[str, Any]] = [
    {
        "id": "EPIC_001_COR",
        "num": 1,
        "code": "COR",
        "title": "Core Workflow Runtime & State Machine",
        "scope": "Deterministic single-owner workflow state machine, typed transition table, and crash-safe execution loop.",
        "days_ago": 150,
        "owner": "mira-chen",
        "specs": [
            ("001_001_COR_STATE_MACHINE", "Workflow State Machine Contract"),
            ("001_002_COR_EXECUTION_LOOP", "Worker Loop & Transition Guards"),
        ],
        "decisions": [
            ("01", "Single-owner CAS state transitions", True, None,
             "Every workflow run state mutation flows through one compare-and-swap transition guard.",
             "Prevents split-brain updates between scheduler heartbeats and worker completions."),
            ("02", "JSON-schema payload envelope v1", False, None,
             "Adopt canonical JSON envelopes with explicit schema_version headers on every step payload.",
             "Enables deterministic replay and zero-downtime rolling upgrades."),
            ("03", "Envelope v1.1 with compact binary headers", True, "02",
             "Upgrade step envelopes to v1.1 with optional zstd compression above 16 KiB.",
             "Cuts median state-log storage footprint by 61% without changing replay semantics."),
        ],
        "cards": [
            ("S1-01", "S1", "core", "G-COR-1", "Define canonical workflow state enum & invariants", [], ["01"], ["001_001_COR_STATE_MACHINE"], ["core", "state-machine"], []),
            ("S1-02", "S1", "core", "G-COR-1", "Implement CAS transition guard & optimistic version check", ["S1-01"], ["01"], ["001_001_COR_STATE_MACHINE"], ["core", "cas"], []),
            ("S1-03", "S1", "core", "G-COR-1", "Build typed step envelope encoder/decoder (v1.1)", ["S1-01"], ["02", "03"], ["001_001_COR_STATE_MACHINE"], ["serialization", "core"], []),
            ("S2-01", "S2", "runtime", "G-COR-2", "Implement single-threaded deterministic step executor", ["S1-02", "S1-03"], ["01"], ["001_002_COR_EXECUTION_LOOP"], ["runtime"], []),
            ("S2-02", "S2", "runtime", "G-COR-2", "Add cooperative cancellation & deadline propagation", ["S2-01"], ["01"], ["001_002_COR_EXECUTION_LOOP"], ["runtime", "cancellation"], []),
            ("S2-03", "S2", "runtime", "G-COR-2", "Wire structured lifecycle hooks & error taxonomy", ["S2-01"], ["03"], ["001_002_COR_EXECUTION_LOOP"], ["runtime", "errors"], []),
            ("S3-01", "S3", "qa", "G-COR-3", "Property-based state machine fuzzer (10k transition traces)", ["S2-02", "S2-03"], ["01"], ["001_001_COR_STATE_MACHINE"], ["testing", "fuzz"], []),
            ("S3-02", "S3", "qa", "G-COR-3", "Crash-recovery restart test suite", ["S2-02"], ["03"], ["001_002_COR_EXECUTION_LOOP"], ["testing", "resilience"], []),
            ("S3-03", "S3", "release", "G-COR-3", "Runtime v0.1 benchmark baseline & sign-off", ["S3-01", "S3-02"], ["01", "03"], ["001_002_COR_EXECUTION_LOOP"], ["benchmark", "release"], []),
        ],
    },
    {
        "id": "EPIC_002_DAG",
        "num": 2,
        "code": "DAG",
        "title": "Deterministic DAG Scheduler & Topological Planner",
        "scope": "Cycle-safe dependency resolver, critical-path planner, fan-out barriers, and deterministic tie-breaking.",
        "days_ago": 138,
        "owner": "devon-okafor",
        "specs": [
            ("002_001_DAG_PLANNER", "DAG Topological Planner & Fan-Out Barriers"),
            ("002_002_DAG_PRIORITY", "Critical-Path Priority Queue Specification"),
        ],
        "decisions": [
            ("01", "Lexicographic deterministic tie-breaking for ready steps", True, None,
             "Break equal-priority DAG scheduling ties strictly by (critical_depth DESC, step_id ASC).",
             "Guarantees identical replay order across Linux and macOS workers."),
            ("02", "Reject dynamic cycle injection at compile time", False, None,
             "Validate graph acyclicity before committing any workflow plan revision.",
             "Prevents runaway runtime deadlocks in nested agent subgraphs."),
        ],
        "cards": [
            ("S1-01", "S1", "scheduler", "G-DAG-1", "Build Kahn topological sorter with cycle diagnostics", [], ["01", "02"], ["002_001_DAG_PLANNER"], ["dag", "scheduler"], ["EPIC_001_COR/S1-01"]),
            ("S1-02", "S1", "scheduler", "G-DAG-1", "Implement fan-out / join barrier state accounting", ["S1-01"], ["02"], ["002_001_DAG_PLANNER"], ["dag", "concurrency"], ["EPIC_001_COR/S2-01"]),
            ("S1-03", "S1", "scheduler", "G-DAG-1", "Add conditional branch pruning & skipped-node propagation", ["S1-01"], ["01"], ["002_001_DAG_PLANNER"], ["dag", "branching"], []),
            ("S2-01", "S2", "scheduler", "G-DAG-2", "Compute weighted critical-path depth per active run", ["S1-02", "S1-03"], ["01"], ["002_002_DAG_PRIORITY"], ["dag", "priority"], []),
            ("S2-02", "S2", "scheduler", "G-DAG-2", "Implement fairness-aware multi-tenant ready queue", ["S2-01"], ["01"], ["002_002_DAG_PRIORITY"], ["scheduler", "fairness"], []),
            ("S2-03", "S2", "scheduler", "G-DAG-2", "Support dynamic map-reduce subgraph expansion", ["S1-02"], ["02"], ["002_001_DAG_PLANNER"], ["dag", "subgraph"], []),
            ("S3-01", "S3", "qa", "G-DAG-3", "Benchmark 5,000-node DAG planning under 15ms p99", ["S2-02", "S2-03"], ["01"], ["002_002_DAG_PRIORITY"], ["benchmark", "performance"], []),
            ("S3-02", "S3", "qa", "G-DAG-3", "Determinism replay matrix across 3 worker topologies", ["S2-02"], ["01"], ["002_001_DAG_PLANNER"], ["testing", "determinism"], ["EPIC_001_COR/S3-01"]),
            ("S3-03", "S3", "release", "G-DAG-3", "DAG scheduler docs & planner contract freeze", ["S3-01", "S3-02"], ["01", "02"], ["002_002_DAG_PRIORITY"], ["docs", "release"], []),
        ],
    },
    {
        "id": "EPIC_003_STR",
        "num": 3,
        "code": "STR",
        "title": "Event Log & Durable Checkpoint Storage",
        "scope": "Append-only workflow event log, WAL-backed PostgreSQL projections, and incremental snapshot compaction.",
        "days_ago": 124,
        "owner": "priya-nair",
        "specs": [
            ("003_001_STR_EVENT_LOG", "Append-Only Event Log Schema & Compaction"),
            ("003_002_STR_SNAPSHOTS", "Checkpoint Snapshot Format & Recovery"),
        ],
        "decisions": [
            ("01", "PostgreSQL 17 partitioned event log with immutable seq IDs", True, None,
             "Partition workflow_events by tenant_bucket and monthly range with monotonic per-run sequence numbers.",
             "Provides strong transactional consistency with predictable vacuum and retention drops."),
            ("02", "Snapshot every 250 events or 60 seconds per active run", False, None,
             "Write periodic compacted run snapshots asynchronously off the hot transition path.",
             "Caps cold recovery time below 120ms even for long-running multi-hour agent sessions."),
        ],
        "cards": [
            ("S1-01", "S1", "storage", "G-STR-1", "Design partitioned workflow_events & runs SQL schema", [], ["01"], ["003_001_STR_EVENT_LOG"], ["storage", "postgres"], ["EPIC_001_COR/S1-02"]),
            ("S1-02", "S1", "storage", "G-STR-1", "Implement idempotent append with sequence CAS guard", ["S1-01"], ["01"], ["003_001_STR_EVENT_LOG"], ["storage", "idempotency"], ["EPIC_001_COR/S1-03"]),
            ("S1-03", "S1", "storage", "G-STR-1", "Build transactional outbox projection writer", ["S1-02"], ["01"], ["003_001_STR_EVENT_LOG"], ["storage", "outbox"], []),
            ("S2-01", "S2", "storage", "G-STR-2", "Implement incremental checkpoint serializer & checksums", ["S1-02"], ["02"], ["003_002_STR_SNAPSHOTS"], ["snapshots", "integrity"], []),
            ("S2-02", "S2", "storage", "G-STR-2", "Build cold-start replay loader from snapshot + tail", ["S2-01", "S1-03"], ["02"], ["003_002_STR_SNAPSHOTS"], ["recovery", "storage"], ["EPIC_002_DAG/S1-02"]),
            ("S2-03", "S2", "storage", "G-STR-2", "Add automated partition rollover & archive exporter", ["S1-03"], ["01"], ["003_001_STR_EVENT_LOG"], ["ops", "storage"], []),
            ("S3-01", "S3", "qa", "G-STR-3", "Verify zero data loss under abrupt primary failover", ["S2-02", "S2-03"], ["01", "02"], ["003_002_STR_SNAPSHOTS"], ["testing", "failover"], []),
            ("S3-02", "S3", "qa", "G-STR-3", "Sustained 25k events/s write & projection soak test", ["S2-02"], ["01"], ["003_001_STR_EVENT_LOG"], ["benchmark", "storage"], []),
            ("S3-03", "S3", "release", "G-STR-3", "Storage migration playbook & recovery runbook", ["S3-01", "S3-02"], ["01", "02"], ["003_002_STR_SNAPSHOTS"], ["docs", "ops"], []),
        ],
    },
    {
        "id": "EPIC_004_WKR",
        "num": 4,
        "code": "WKR",
        "title": "Distributed Worker Pool & Lease Coordinator",
        "scope": "Pull-based worker dispatch, fencing-token leases, heartbeat expiry, and graceful drain.",
        "days_ago": 112,
        "owner": "tomas-silva",
        "specs": [
            ("004_001_WKR_LEASES", "Fencing-Token Lease Protocol"),
            ("004_002_WKR_AUTOSCALE", "Worker Pool Heartbeats & Graceful Drain"),
        ],
        "decisions": [
            ("01", "Monotonic fencing tokens on every worker task lease", True, None,
             "Require storage writes to verify the caller's lease fencing token matches the latest issued epoch.",
             "Eliminates zombie-worker duplicate writes after GC pauses or network partitions."),
            ("02", "Adaptive lease TTL with jittered renewal at 40% interval", False, None,
             "Renew active task leases at 40% TTL with +/-15% jitter to avoid thundering herds.",
             "Prevents synchronized lease expiration spikes during bursty fan-out workloads."),
        ],
        "cards": [
            ("S1-01", "S1", "workers", "G-WKR-1", "Implement lease acquisition & fencing-token allocator", [], ["01"], ["004_001_WKR_LEASES"], ["workers", "leases"], ["EPIC_003_STR/S1-02"]),
            ("S1-02", "S1", "workers", "G-WKR-1", "Enforce fencing-token validation on step commit API", ["S1-01"], ["01"], ["004_001_WKR_LEASES"], ["workers", "safety"], ["EPIC_001_COR/S1-02"]),
            ("S1-03", "S1", "workers", "G-WKR-1", "Build pull-based long-poll task dispatcher", ["S1-01"], ["02"], ["004_002_WKR_AUTOSCALE"], ["workers", "dispatch"], ["EPIC_002_DAG/S2-02"]),
            ("S2-01", "S2", "workers", "G-WKR-2", "Add jittered heartbeat renewal & zombie reaper", ["S1-02", "S1-03"], ["02"], ["004_002_WKR_AUTOSCALE"], ["workers", "heartbeats"], []),
            ("S2-02", "S2", "workers", "G-WKR-2", "Implement SIGTERM graceful drain & lease handoff", ["S2-01"], ["01"], ["004_002_WKR_AUTOSCALE"], ["workers", "ops"], []),
            ("S2-03", "S2", "workers", "G-WKR-2", "Expose worker pool saturation & queue-depth metrics", ["S1-03"], ["02"], ["004_002_WKR_AUTOSCALE"], ["metrics", "workers"], []),
            ("S3-01", "S3", "qa", "G-WKR-3", "Jepsen-style split-brain zombie-worker fencing test", ["S2-01", "S2-02"], ["01"], ["004_001_WKR_LEASES"], ["testing", "chaos"], []),
            ("S3-02", "S3", "qa", "G-WKR-3", "Rolling deployment zero-drop drain verification", ["S2-02", "S2-03"], ["02"], ["004_002_WKR_AUTOSCALE"], ["testing", "ops"], []),
            ("S3-03", "S3", "release", "G-WKR-3", "Worker autoscaling tuning guide & SLO targets", ["S3-01", "S3-02"], ["01", "02"], ["004_002_WKR_AUTOSCALE"], ["docs", "workers"], []),
        ],
    },
    {
        "id": "EPIC_005_SAN",
        "num": 5,
        "code": "SAN",
        "title": "Sandboxed Tool Execution & Resource Quotas",
        "scope": "MicroVM/container tool isolation, egress allowlists, per-step CPU/RAM/wall-clock quotas, and secret scrubbing.",
        "days_ago": 99,
        "owner": "elena-kovacs",
        "specs": [
            ("005_001_SAN_ISOLATION", "Tool Sandbox Isolation & Network Egress Policy"),
            ("005_002_SAN_QUOTAS", "Per-Tenant Compute Quotas & Secret Redaction"),
        ],
        "decisions": [
            ("01", "Deny-by-default egress inside all tool sandboxes", True, None,
             "Block all outbound network connections from tool sandboxes unless explicitly allowlisted per tool.",
             "Prevents prompt-injected agent steps from exfiltrating workspace tokens or internal metadata."),
            ("02", "Structured secret-scrubbing filter on stdout/stderr artifacts", True, None,
             "Pass every captured tool stream through deterministic secret-pattern redaction before persistence.",
             "Ensures API keys never land in event logs, traces, or shared memory buses."),
        ],
        "cards": [
            ("S1-01", "S1", "security", "G-SAN-1", "Define sandbox capability manifest & syscall profile", [], ["01"], ["005_001_SAN_ISOLATION"], ["security", "sandbox"], ["EPIC_004_WKR/S1-03"]),
            ("S1-02", "S1", "security", "G-SAN-1", "Implement cgroup v2 CPU, memory & PID quota enforcer", ["S1-01"], ["01"], ["005_002_SAN_QUOTAS"], ["sandbox", "quotas"], []),
            ("S1-03", "S1", "security", "G-SAN-1", "Build default-deny egress proxy & domain allowlist", ["S1-01"], ["01"], ["005_001_SAN_ISOLATION"], ["security", "network"], []),
            ("S2-01", "S2", "security", "G-SAN-2", "Implement streaming secret redactor for tool outputs", ["S1-02"], ["02"], ["005_002_SAN_QUOTAS"], ["security", "redaction"], ["EPIC_003_STR/S1-02"]),
            ("S2-02", "S2", "security", "G-SAN-2", "Add ephemeral read-only workspace mount & artifact staging", ["S1-02", "S1-03"], ["01"], ["005_001_SAN_ISOLATION"], ["sandbox", "filesystem"], []),
            ("S2-03", "S2", "security", "G-SAN-2", "Enforce per-tenant concurrency & token-budget ceilings", ["S1-02"], ["02"], ["005_002_SAN_QUOTAS"], ["quotas", "tenants"], []),
            ("S3-01", "S3", "qa", "G-SAN-3", "Red-team sandbox escape & egress bypass verification", ["S2-01", "S2-02"], ["01", "02"], ["005_001_SAN_ISOLATION"], ["security", "testing"], []),
            ("S3-02", "S3", "qa", "G-SAN-3", "Cold-start latency optimization (<90ms p95 warm pool)", ["S2-02", "S2-03"], ["01"], ["005_002_SAN_QUOTAS"], ["performance", "sandbox"], []),
            ("S3-03", "S3", "release", "G-SAN-3", "Security threat model & sandbox hardening checklist", ["S3-01", "S3-02"], ["01", "02"], ["005_001_SAN_ISOLATION"], ["security", "docs"], []),
        ],
    },
    {
        "id": "EPIC_006_MEM",
        "num": 6,
        "code": "MEM",
        "title": "Context Graph & Shared Memory Bus",
        "scope": "Typed artifact bus, vector+lexical recall indexes, scoped agent memory namespaces, and TTL compaction.",
        "days_ago": 86,
        "owner": "mira-chen",
        "specs": [
            ("006_001_MEM_BUS", "Shared Context Bus & Namespace Scoping"),
            ("006_002_MEM_RECALL", "Hybrid Lexical + Vector Memory Recall"),
        ],
        "decisions": [
            ("01", "Content-addressed immutable artifact blobs on memory bus", True, None,
             "Store large agent artifacts by SHA-256 digest and pass lightweight typed references across DAG steps.",
             "Prevents context-window bloat and keeps workflow event logs fast and compact."),
            ("02", "Explicit namespace ACLs on cross-agent memory reads", False, None,
             "Require every agent step to declare readable memory namespaces in its workflow manifest.",
             "Guarantees deterministic replay and enforces least-privilege context sharing."),
        ],
        "cards": [
            ("S1-01", "S1", "memory", "G-MEM-1", "Implement content-addressed blob store & digest API", [], ["01"], ["006_001_MEM_BUS"], ["memory", "storage"], ["EPIC_003_STR/S2-01"]),
            ("S1-02", "S1", "memory", "G-MEM-1", "Build scoped memory namespace registry & read ACLs", ["S1-01"], ["02"], ["006_001_MEM_BUS"], ["memory", "security"], ["EPIC_005_SAN/S2-02"]),
            ("S1-03", "S1", "memory", "G-MEM-1", "Wire typed step-output handoff pointers into runtime", ["S1-01"], ["01"], ["006_001_MEM_BUS"], ["memory", "runtime"], ["EPIC_001_COR/S2-01"]),
            ("S2-01", "S2", "memory", "G-MEM-2", "Index memory entries with BM25 + dense vector embeddings", ["S1-02"], ["01"], ["006_002_MEM_RECALL"], ["search", "embeddings"], []),
            ("S2-02", "S2", "memory", "G-MEM-2", "Implement reciprocal rank fusion & recency decay", ["S2-01"], ["02"], ["006_002_MEM_RECALL"], ["search", "ranking"], []),
            ("S2-03", "S2", "memory", "G-MEM-2", "Add TTL eviction & provenance-preserving compaction", ["S1-02", "S1-03"], ["01"], ["006_001_MEM_BUS"], ["memory", "compaction"], []),
            ("S3-01", "S3", "qa", "G-MEM-3", "Recall quality benchmark across 100k synthetic artifacts", ["S2-02"], ["01"], ["006_002_MEM_RECALL"], ["benchmark", "search"], []),
            ("S3-02", "S3", "qa", "G-MEM-3", "Namespace isolation & ACL leakage audit tests", ["S2-02", "S2-03"], ["02"], ["006_001_MEM_BUS"], ["security", "testing"], []),
            ("S3-03", "S3", "release", "G-MEM-3", "Context bus cookbook & memory sizing guidelines", ["S3-01", "S3-02"], ["01", "02"], ["006_002_MEM_RECALL"], ["docs", "memory"], []),
        ],
    },
    {
        "id": "EPIC_007_RET",
        "num": 7,
        "code": "RET",
        "title": "Retry Policies, Backoff & Dead-Letter Queues",
        "scope": "Configurable exponential backoff with full jitter, idempotency keys, circuit breakers, and DLQ replay.",
        "days_ago": 74,
        "owner": "tomas-silva",
        "specs": [
            ("007_001_RET_BACKOFF", "Retry Policy & Circuit-Breaker State Machine"),
            ("007_002_RET_DLQ", "Dead-Letter Queue Storage & Operator Replay"),
        ],
        "decisions": [
            ("01", "Full-jitter exponential backoff as universal default", True, None,
             "Default all transient step retries to full-jitter exponential backoff capped at 5 minutes.",
             "Prevents retry storms against upstream model providers and databases during brownouts."),
            ("02", "Separate poison-pill schema errors from retryable faults", False, None,
             "Route deterministic validation and 4xx contract failures directly to DLQ without wasting retries.",
             "Preserves budget and surfaces schema regressions immediately."),
        ],
        "cards": [
            ("S1-01", "S1", "reliability", "G-RET-1", "Define retry policy DSL & error classification matrix", [], ["01", "02"], ["007_001_RET_BACKOFF"], ["retries", "reliability"], ["EPIC_001_COR/S2-03"]),
            ("S1-02", "S1", "reliability", "G-RET-1", "Implement full-jitter backoff timer wheel", ["S1-01"], ["01"], ["007_001_RET_BACKOFF"], ["retries", "scheduler"], ["EPIC_002_DAG/S2-02"]),
            ("S1-03", "S1", "reliability", "G-RET-1", "Build per-provider adaptive circuit breaker", ["S1-01"], ["01"], ["007_001_RET_BACKOFF"], ["circuit-breaker", "reliability"], []),
            ("S2-01", "S2", "reliability", "G-RET-2", "Create durable dead-letter queue table & inspection API", ["S1-02"], ["02"], ["007_002_RET_DLQ"], ["dlq", "storage"], ["EPIC_003_STR/S1-03"]),
            ("S2-02", "S2", "reliability", "G-RET-2", "Implement selective & batch DLQ replay with dry-run", ["S2-01", "S1-03"], ["02"], ["007_002_RET_DLQ"], ["dlq", "ops"], []),
            ("S3-01", "S3", "qa", "G-RET-3", "Fault-injection brownout simulation (50% 429/503 rate)", ["S1-03", "S2-02"], ["01"], ["007_001_RET_BACKOFF"], ["chaos", "testing"], []),
            ("S3-02", "S3", "qa", "G-RET-3", "Idempotency verification across 1,000 forced redeliveries", ["S2-02"], ["02"], ["007_002_RET_DLQ"], ["testing", "idempotency"], ["EPIC_004_WKR/S1-02"]),
            ("S3-03", "S3", "release", "G-RET-3", "Operator DLQ triage runbook & retry presets", ["S3-01", "S3-02"], ["01", "02"], ["007_002_RET_DLQ"], ["docs", "ops"], []),
        ],
    },
    {
        "id": "EPIC_008_AUT",
        "num": 8,
        "code": "AUT",
        "title": "Tenant Isolation, RBAC & Signed Audit Ledger",
        "scope": "Row-level tenant isolation, fine-grained RBAC scopes, API key rotation, and hash-chained audit logs.",
        "days_ago": 62,
        "owner": "elena-kovacs",
        "specs": [
            ("008_001_AUT_RBAC", "Multi-Tenant RBAC & Row-Level Security Contract"),
            ("008_002_AUT_AUDIT", "Tamper-Evident Hash-Chained Audit Log"),
        ],
        "decisions": [
            ("01", "PostgreSQL RLS enforced on every tenant-scoped table", True, None,
             "Enable FORCE ROW LEVEL SECURITY with session-scoped tenant context on all multi-tenant tables.",
             "Provides defense-in-depth so a missed WHERE clause can never leak cross-tenant rows."),
            ("02", "Ed25519 daily root-hash anchoring for audit ledger", False, None,
             "Sign daily Merkle roots of administrative audit events with rotatable Ed25519 keys.",
             "Enables external compliance verification without third-party SaaS lock-in."),
        ],
        "cards": [
            ("S1-01", "S1", "security", "G-AUT-1", "Define tenant, role, and scoped capability model", [], ["01"], ["008_001_AUT_RBAC"], ["auth", "rbac"], ["EPIC_003_STR/S1-01"]),
            ("S1-02", "S1", "security", "G-AUT-1", "Apply FORCE RLS policies & tenant session middleware", ["S1-01"], ["01"], ["008_001_AUT_RBAC"], ["postgres", "rls", "security"], []),
            ("S1-03", "S1", "security", "G-AUT-1", "Implement prefixed scoped API keys with dual-key rotation", ["S1-01"], ["01"], ["008_001_AUT_RBAC"], ["auth", "keys"], []),
            ("S2-01", "S2", "security", "G-AUT-2", "Build hash-chained admin & policy mutation audit log", ["S1-02"], ["02"], ["008_002_AUT_AUDIT"], ["audit", "security"], []),
            ("S2-02", "S2", "security", "G-AUT-2", "Add Ed25519 daily root signing & CLI verifier", ["S2-01"], ["02"], ["008_002_AUT_AUDIT"], ["crypto", "audit"], []),
            ("S2-03", "S2", "security", "G-AUT-2", "Wire RBAC enforcement into sandbox & memory ACLs", ["S1-02", "S1-03"], ["01"], ["008_001_AUT_RBAC"], ["rbac", "integration"], ["EPIC_005_SAN/S2-03", "EPIC_006_MEM/S1-02"]),
            ("S3-01", "S3", "qa", "G-AUT-3", "Cross-tenant isolation penetration & RLS matrix tests", ["S2-03"], ["01"], ["008_001_AUT_RBAC"], ["security", "testing"], []),
            ("S3-02", "S3", "qa", "G-AUT-3", "Audit chain tamper-detection & key-rotation drills", ["S2-02"], ["02"], ["008_002_AUT_AUDIT"], ["audit", "testing"], []),
            ("S3-03", "S3", "release", "G-AUT-3", "Enterprise security compliance guide & SOC2 mapping", ["S3-01", "S3-02"], ["01", "02"], ["008_002_AUT_AUDIT"], ["docs", "compliance"], []),
        ],
    },
    {
        "id": "EPIC_009_API",
        "num": 9,
        "code": "API",
        "title": "Control Plane REST, gRPC & Streaming Gateway",
        "scope": "Versioned REST/gRPC control plane, Server-Sent Events run streaming, OpenAPI 3.1 contract, and rate limits.",
        "days_ago": 50,
        "owner": "devon-okafor",
        "specs": [
            ("009_001_API_GATEWAY", "Control Plane REST & gRPC Service Contract"),
            ("009_002_API_STREAMING", "SSE & gRPC Bi-Directional Run Streaming"),
        ],
        "decisions": [
            ("01", "Protobuf-first internal & gRPC schemas with generated OpenAPI", True, None,
             "Author all control-plane contracts in Protobuf and generate REST/OpenAPI bindings automatically.",
             "Prevents wire drift between Python/TS SDKs, CLI, and server handlers."),
            ("02", "Token-bucket rate limiting with Retry-After headers", False, None,
             "Enforce per-tenant burst & sustained limits at the gateway with standard RFC 9110 headers.",
             "Protects control-plane availability under noisy-neighbor spikes."),
        ],
        "cards": [
            ("S1-01", "S1", "api", "G-API-1", "Author Protobuf v1 definitions for runs, steps & events", [], ["01"], ["009_001_API_GATEWAY"], ["api", "protobuf"], ["EPIC_001_COR/S1-03"]),
            ("S1-02", "S1", "api", "G-API-1", "Generate OpenAPI 3.1 spec & REST gateway handlers", ["S1-01"], ["01"], ["009_001_API_GATEWAY"], ["api", "openapi"], ["EPIC_008_AUT/S1-03"]),
            ("S1-03", "S1", "api", "G-API-1", "Implement token-bucket rate limiter & quota headers", ["S1-02"], ["02"], ["009_001_API_GATEWAY"], ["api", "rate-limit"], []),
            ("S2-01", "S2", "api", "G-API-2", "Build resumable SSE run-event stream with Last-Event-ID", ["S1-02"], ["01"], ["009_002_API_STREAMING"], ["streaming", "sse"], ["EPIC_003_STR/S1-03"]),
            ("S2-02", "S2", "api", "G-API-2", "Implement gRPC worker bi-directional control channel", ["S1-01"], ["01"], ["009_002_API_STREAMING"], ["grpc", "workers"], ["EPIC_004_WKR/S1-03"]),
            ("S2-03", "S2", "api", "G-API-2", "Add idempotency-key middleware on mutating POST routes", ["S1-03"], ["02"], ["009_001_API_GATEWAY"], ["api", "idempotency"], ["EPIC_007_RET/S1-01"]),
            ("S3-01", "S3", "qa", "G-API-3", "Contract-compatibility CI suite & fuzzing harness", ["S2-01", "S2-02", "S2-03"], ["01"], ["009_001_API_GATEWAY"], ["testing", "api"], []),
            ("S3-02", "S3", "qa", "G-API-3", "10k concurrent SSE stream fan-out memory benchmark", ["S2-01"], ["02"], ["009_002_API_STREAMING"], ["benchmark", "streaming"], []),
            ("S3-03", "S3", "release", "G-API-3", "API reference portal & backward-compatibility policy", ["S3-01", "S3-02"], ["01", "02"], ["009_001_API_GATEWAY"], ["docs", "api"], []),
        ],
    },
    {
        "id": "EPIC_010_SDK",
        "num": 10,
        "code": "SDK",
        "title": "Python & TypeScript Agent Authoring SDKs",
        "scope": "Ergonomic decorator/builder APIs, typed tool schemas, local replay debugger, and zero-boilerplate streaming.",
        "days_ago": 39,
        "owner": "soren-lindqvist",
        "specs": [
            ("010_001_SDK_PYTHON", "Python Async SDK & Workflow Decorators"),
            ("010_002_SDK_TYPESCRIPT", "TypeScript ESM SDK & Strict Schema Inference"),
        ],
        "decisions": [
            ("01", "Zero-magic explicit step boundaries in both SDKs", True, None,
             "Require every side-effecting call to be wrapped in an explicit @step / step() boundary.",
             "Makes deterministic replay guarantees obvious and auditable for developers."),
            ("02", "Shared cross-language conformance fixture suite", False, None,
             "Maintain one language-agnostic JSON fixture suite executed by both Python and TypeScript CI.",
             "Prevents subtle serialization or retry divergence between SDKs."),
        ],
        "cards": [
            ("S1-01", "S1", "sdk", "G-SDK-1", "Build Python async client & generated Protobuf bindings", [], ["01"], ["010_001_SDK_PYTHON"], ["sdk", "python"], ["EPIC_009_API/S1-01"]),
            ("S1-02", "S1", "sdk", "G-SDK-1", "Implement Python @workflow / @step decorators & typing", ["S1-01"], ["01"], ["010_001_SDK_PYTHON"], ["sdk", "python"], []),
            ("S1-03", "S1", "sdk", "G-SDK-1", "Build TypeScript ESM client with Zod schema inference", [], ["01"], ["010_002_SDK_TYPESCRIPT"], ["sdk", "typescript"], ["EPIC_009_API/S1-02"]),
            ("S2-01", "S2", "sdk", "G-SDK-2", "Add TypeScript workflow builder & typed stream iterator", ["S1-03"], ["01"], ["010_002_SDK_TYPESCRIPT"], ["sdk", "streaming"], ["EPIC_009_API/S2-01"]),
            ("S2-02", "S2", "sdk", "G-SDK-2", "Build local offline replay debugger CLI for both SDKs", ["S1-02", "S2-01"], ["02"], ["010_001_SDK_PYTHON"], ["cli", "dx"], ["EPIC_003_STR/S2-02"]),
            ("S2-03", "S2", "sdk", "G-SDK-2", "Implement shared cross-language conformance test suite", ["S1-02", "S2-01"], ["02"], ["010_002_SDK_TYPESCRIPT"], ["testing", "sdk"], []),
            ("S3-01", "S3", "qa", "G-SDK-3", "Publish PyPI/npm release candidates & smoke-test installs", ["S2-02", "S2-03"], ["02"], ["010_001_SDK_PYTHON"], ["release", "sdk"], []),
            ("S3-02", "S3", "qa", "G-SDK-3", "Type-check matrix (mypy strict + tsc strict + pyright)", ["S2-03"], ["01"], ["010_002_SDK_TYPESCRIPT"], ["typing", "qa"], []),
            ("S3-03", "S3", "release", "G-SDK-3", "Quickstart templates & multi-agent tutorial notebooks", ["S3-01", "S3-02"], ["01", "02"], ["010_001_SDK_PYTHON"], ["docs", "examples"], []),
        ],
    },
    {
        "id": "EPIC_011_EVL",
        "num": 11,
        "code": "EVL",
        "title": "Evaluation Harness & Replay Benchmarks",
        "scope": "Deterministic trace replay against golden datasets, latency/cost regression gates, and rubric scorers.",
        "days_ago": 28,
        "owner": "priya-nair",
        "specs": [
            ("011_001_EVL_HARNESS", "Deterministic Replay & Golden Dataset Runner"),
            ("011_002_EVL_SCORERS", "Statistical Regression Gates & Rubric Scorers"),
        ],
        "decisions": [
            ("01", "Block release promotion on >5% latency or accuracy regression", True, None,
             "Require CI benchmark runs to pass bootstrapped confidence bounds against the baseline ledger.",
             "Catches silent prompt, planner, or serialization regressions before release."),
            ("02", "Record reproducible seed & model snapshot metadata on every eval", False, None,
             "Persist dataset digest, harness SHA, and provider version alongside every evaluation report.",
             "Makes historical benchmark comparisons auditable months later."),
        ],
        "cards": [
            ("S1-01", "S1", "evals", "G-EVL-1", "Define golden trace dataset format & digest manifest", [], ["02"], ["011_001_EVL_HARNESS"], ["evals", "datasets"], ["EPIC_003_STR/S2-02"]),
            ("S1-02", "S1", "evals", "G-EVL-1", "Build deterministic cassette stubber for model & tool calls", ["S1-01"], ["02"], ["011_001_EVL_HARNESS"], ["evals", "replay"], ["EPIC_010_SDK/S2-02"]),
            ("S1-03", "S1", "evals", "G-EVL-1", "Implement parallel benchmark runner with cost ledger", ["S1-02"], ["01"], ["011_001_EVL_HARNESS"], ["evals", "performance"], []),
            ("S2-01", "S2", "evals", "G-EVL-2", "Build pluggable exact-match, JSON-diff & rubric scorers", ["S1-02"], ["01"], ["011_002_EVL_SCORERS"], ["evals", "scoring"], []),
            ("S2-02", "S2", "evals", "G-EVL-2", "Add bootstrap CI regression detector & markdown diff", ["S1-03", "S2-01"], ["01"], ["011_002_EVL_SCORERS"], ["evals", "ci"], []),
            ("S3-01", "S3", "qa", "G-EVL-3", "Run 1,000-trace nightly suite & publish baseline ledger", ["S2-02"], ["01", "02"], ["011_002_EVL_SCORERS"], ["benchmark", "evals"], []),
            ("S3-02", "S3", "qa", "G-EVL-3", "Verify deterministic reproducibility across 5 consecutive runs", ["S3-01"], ["02"], ["011_001_EVL_HARNESS"], ["testing", "determinism"], []),
            ("S3-03", "S3", "release", "G-EVL-3", "Author evaluation authoring guide & CI workflow template", ["S3-02"], ["01"], ["011_002_EVL_SCORERS"], ["docs", "evals"], []),
        ],
    },
]


def _fmt_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def _decision_block(
    did: str,
    title: str,
    dt_str: str,
    by: str,
    decision: str,
    rationale: str,
    *,
    standing: bool = False,
    supersedes: str | None = None,
    source: str = "Architecture review",
) -> str:
    lines = [
        f"## {did} — {title}",
        "",
        f"- **date/time (ET):** {dt_str}",
        f"- **by:** {by}",
        f"- **decision:** {decision}",
        "- **verbatim:** none recorded",
        f"- **rationale:** {rationale}",
        f"- **supersedes:** {supersedes if supersedes else '[]'}",
    ]
    if standing:
        lines.append("- **standing:** true")
        lines.append("- **reviewed_by_owner:** yes")
    lines.append(f"- **source:** {source}")
    lines.append("")
    return "\n".join(lines)


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _rewrite_card_body_and_meta(
    card_path: Path,
    *,
    scope: str,
    acceptance: str,
    key_facts: str,
    history_lines: list[str],
    remaining: str,
    created: str,
    updated: str,
    priority: int | None = None,
    hold: bool = False,
    hold_reason: str | None = None,
) -> None:
    """Replace template placeholders with rich, realistic card content and deterministic dates."""
    raw = card_path.read_text(encoding="utf-8")
    parts = raw.split("---\n", 2)
    assert len(parts) == 3, f"Unexpected card format in {card_path}"
    fm_lines = parts[1].splitlines()
    new_fm: list[str] = []
    seen_created = False
    seen_updated = False
    seen_priority = False
    for line in fm_lines:
        if line.startswith("created:"):
            new_fm.append(f'created: "{created}"')
            seen_created = True
        elif line.startswith("updated:"):
            new_fm.append(f'updated: "{updated}"')
            seen_updated = True
        elif line.startswith("priority:") and priority is not None:
            new_fm.append(f"priority: {priority}")
            seen_priority = True
        else:
            new_fm.append(line)
            if line.startswith("status:") and priority is not None and not seen_priority:
                new_fm.append(f"priority: {priority}")
                seen_priority = True
            if line.startswith("status:") and hold:
                new_fm.append("hold: true")
                if hold_reason:
                    new_fm.append(f'hold_reason: "{hold_reason}"')
    if not seen_created:
        new_fm.append(f'created: "{created}"')
    if not seen_updated:
        new_fm.append(f'updated: "{updated}"')

    # Extract title heading
    title_line = next((l for l in parts[2].splitlines() if l.startswith("# ")), "# Card")
    body = "\n".join([
        "",
        title_line,
        "",
        "## Scope",
        "",
        scope,
        "",
        "## Acceptance",
        "",
        acceptance,
        "",
        "## Key facts",
        "",
        key_facts,
        "",
        "## History",
        "",
        *[f"- {h}" for h in history_lines],
        "",
        "## Remaining",
        "",
        remaining,
        "",
    ])
    card_path.write_text("---\n" + "\n".join(new_fm) + "\n---\n" + body, encoding="utf-8")


def _write_epic_charter(
    ep_dir: Path,
    epic_id: str,
    title: str,
    status: str,
    scope: str,
    created: str,
    goal: str,
    in_scope: str,
    out_scope: str,
    rules: list[str],
    spec_ids: list[str],
) -> None:
    open_items = '["none"]' if status == "complete" else '["execution state: see _eos/STATE.md and _eos/work/ cards"]'
    tracked_by = '["_eos/STATE.md"]'
    content = f"""---
id: {epic_id}
title: "{title}"
status: {status}
scope: "{scope}"
supersedes: []
superseded_by: []
corrects: []
tracked_by: {tracked_by}
open_items: {open_items}
created: "{created}"
---

# {title} — Charter

## Goal and north star

{goal}

## Scope and non-goals

- **In scope:** {in_scope}
- **Not in scope:** {out_scope}

## Standing rules

{chr(10).join(f"- {r}" for r in rules)}

## Specs

{chr(10).join(f"- `{sid}`" for sid in spec_ids)}
"""
    _write_text(ep_dir / "_eos" / "EPIC.md", content)


def _write_epic_plan(
    ep_dir: Path,
    title: str,
    gates: list[tuple[str, str, str]],
    stages: list[tuple[str, str, str]],
    fixed_times: list[tuple[str, str, str]] | None = None,
) -> None:
    lines = [
        f"# {title} — Plan",
        "",
        "Stages, gates, and fixed milestones. Individual tasks live in `_eos/work/<ID>.md`.",
        "",
        "## Stages",
        "",
        "| Stage | Goal | Exit Gate |",
        "| --- | --- | --- |",
        *[f"| {s} | {g} | {e} |" for s, g, e in stages],
        "",
        "## Gates",
        "",
        "| Gate | Exit Condition | Cards |",
        "| --- | --- | --- |",
        *[f"| {g} | {c} | {cs} |" for g, c, cs in gates],
        "",
        "## Fixed times",
        "",
        "| Item | Time | Rule |",
        "| --- | --- | --- |",
        *[f"| {i} | {t} | {r} |" for i, t, r in (fixed_times or [("Release readiness review", "**Done**", "Sign-off by Maintainer Council")])],
        "",
    ]
    _write_text(ep_dir / "_eos" / "PLAN.md", "\n".join(lines))


def _write_master_doc(
    ep_dir: Path,
    num: int,
    code: str,
    title: str,
    scope: str,
    cards_table: list[tuple[str, str, str, str, list[str]]],
    code_snippet: str,
    checklist: list[str],
    extra_sections: str = "",
) -> str:
    fname = f"{num:03d}_000_{code}_MASTER_ORCHESTRATION.md"
    rows = "\n".join(
        f"| `{cid}` | {ctitle} | {stage} | {status} | {', '.join(f'`{t}`' for t in tags)} |"
        for cid, ctitle, stage, status, tags in cards_table
    )
    md = f"""# {num:03d}_000_{code} — {title}

> **Meridian Orchestration Master** · Scope: {scope}

## Architecture Overview

{scope} All mutable execution state is owned by `_eos/work/*.md` cards and audited through append-only `_eos/DECISIONS.md` rulings.

```yaml
{code_snippet.strip()}
```

## Work Index & Tag Taxonomy

| Card ID | Deliverable | Stage | Snapshot Status | Tags |
| --- | --- | --- | --- | --- |
{rows}

## Verification Checklist

{chr(10).join(f"- {item}" for item in checklist)}
{extra_sections}
"""
    _write_text(ep_dir / fname, md)
    return fname[:-3]


def _write_child_spec(ep_dir: Path, spec_id: str, title: str, epic_id: str, summary: str, contract_code: str) -> None:
    md = f"""# {spec_id} — {title}

**Owning Epic:** `{epic_id}`

## 1. Purpose & Design Invariants

{summary}

## 2. Interface Contract

```python
{contract_code.strip()}
```

## 3. Acceptance & Observability Criteria

- Deterministic behavior verified across clean replays with zero nondeterministic clock reads.
- Full unit + integration coverage wired into Meridian CI with zero skipped assertions.
- Structured metrics exported with tenant-safe labels and bounded cardinality.
"""
    _write_text(ep_dir / "specs" / f"{spec_id}.md", md)


def _write_evidence_md(ep_dir: Path, rel_name: str, card_id: str, title: str, epic_id: str, stamp: str, metric_line: str) -> str:
    rel_path = f"evidence/{rel_name}"
    md = f"""# Verification Evidence — {epic_id}/{card_id}

- **Deliverable:** {title}
- **Verified at:** {stamp} ET
- **Result:** PASS
- **Key Metric:** {metric_line}

## Command Transcript Summary

```text
$ pytest tests/{epic_id.lower()}/test_{card_id.lower().replace('-', '_')}.py -v
collected 14 items
14 passed in 1.42s
```
"""
    _write_text(ep_dir / rel_path, md)
    return rel_path


def _ensure_state_standing_rulings(ep_dir: Path, standing_lines: list[str], authority: str) -> None:
    state_path = ep_dir / "_eos" / "STATE.md"
    if not state_path.is_file() or not standing_lines:
        return
    txt = state_path.read_text(encoding="utf-8")
    heading = f"## STANDING RULINGS OF {authority.upper()}"
    bullets = "\n".join(f"- {l}" for l in standing_lines)
    if heading in txt:
        idx = txt.index(heading) + len(heading)
        nxt = txt.find("\n## ", idx)
        if nxt == -1:
            txt = txt[:idx] + "\n\n" + bullets + "\n"
        else:
            txt = txt[:idx] + "\n\n" + bullets + "\n" + txt[nxt:]
    else:
        block = f"\n{heading}\n\n{bullets}\n"
        txt = txt + block
    state_path.write_text(txt, encoding="utf-8")


def _clean_scope(title: str, spec_ref: str) -> str:
    """Turn an imperative card title into crisp natural scope prose with zero double verbs."""
    t = title.strip()
    if t.endswith("."):
        t = t[:-1]
    return f"{t} in accordance with `{spec_ref}`."


def generate_showcase(as_of: date) -> dict[str, Any]:
    """Generate the complete Meridian showcase repository under DEMO_ROOT."""
    # Ensure config exists before importing epic so eos_config loads Meridian's settings
    cfg_path = DEMO_ROOT / "eos" / "eos_repo_config.yaml"
    _write_text(cfg_path, REPO_CONFIG_YAML)
    _write_text(DEMO_ROOT / "README.md", DEMO_README)

    os.environ["EXAMPLE_EOS_CONFIG"] = str(cfg_path)
    import eos_config
    eos_config._CONFIG = None  # reset cached config if re-invoked in-process
    import epic as epic_mod
    import streams as streams_mod

    # Cleanly remove any previous generated specs inside DEMO_ROOT only
    specs_root = DEMO_ROOT / "specs"
    if specs_root.exists():
        import shutil
        resolved_specs = specs_root.resolve()
        if not resolved_specs.is_relative_to(DEMO_ROOT.resolve()) or resolved_specs == DEMO_ROOT.resolve():
            raise RuntimeError(f"Refusing to clean unexpected path: {resolved_specs}")
        shutil.rmtree(resolved_specs)

    created_epics: list[Path] = []
    as_of_dt = datetime(as_of.year, as_of.month, as_of.day, 14, 30, tzinfo=epic_mod.ET)

    # ------------------------------------------------------------------
    # 1. Historical Completed Epics (EPIC_001_COR .. EPIC_011_EVL)
    # ------------------------------------------------------------------
    for spec in HISTORICAL_EPICS:
        ep_dir = specs_root / "epics" / spec["id"]
        created_d = as_of - timedelta(days=spec["days_ago"])
        finished_d = as_of - timedelta(days=max(14, spec["days_ago"] - 11))
        epic_mod.init_epic(ep_dir, spec["id"], spec["title"], light=False, scope=spec["scope"])
        ep = epic_mod.load_epic(ep_dir)

        _write_epic_charter(
            ep_dir,
            spec["id"],
            spec["title"],
            "complete",
            spec["scope"],
            _fmt_date(created_d),
            f"Deliver production-grade {spec['title'].lower()} with full deterministic test coverage.",
            spec["scope"],
            "Cross-region federation and v2 distributed observability (deferred to later epics).",
            [
                "Every transition and API change must preserve deterministic replay.",
                "All completed cards require local verification evidence under evidence/.",
            ],
            [sid for sid, _ in spec["specs"]],
        )

        # Decisions
        dec_blocks = [f"# {spec['title']} — Decisions\n\nAppend-only architectural rulings for `{spec['id']}`.\n"]
        did_map: dict[str, str] = {}
        standing_lines: list[str] = []
        for idx, (suffix, dtitle, is_standing, sup_key, dtext, drat) in enumerate(spec["decisions"]):
            d_day = created_d + timedelta(days=idx * 2 + 1)
            did = f"D-{d_day.strftime('%Y%m%d')}-{suffix}"
            did_map[suffix] = did
            sup_id = did_map[sup_key] if sup_key else None
            dec_blocks.append(
                _decision_block(
                    did,
                    dtitle,
                    f"{_fmt_date(d_day)} 11:{10 + idx * 12:02d}",
                    "Maintainer Council" if is_standing else spec["owner"],
                    dtext,
                    drat,
                    standing=is_standing,
                    supersedes=sup_id,
                    source=f"{spec['specs'][0][0]} §1",
                )
            )
            if is_standing:
                standing_lines.append(f"**{did}** — {dtitle}: {dtext}")
        _write_text(ep.eos / "DECISIONS.md", "\n".join(dec_blocks))

        # Child specs
        for s_idx, (sid, stitle) in enumerate(spec["specs"]):
            _write_child_spec(
                ep_dir,
                sid,
                stitle,
                spec["id"],
                f"Specification covering {stitle.lower()} for Meridian `{spec['id']}`.",
                f"class {spec['code']}Contract{s_idx + 1}:\n    version: str = '1.{s_idx}'\n    epic_id: str = '{spec['id']}'\n    deterministic: bool = True\n",
            )

        # Gates & PLAN.md
        gate_names = sorted({c[3] for c in spec["cards"]})
        gates = [
            (g, f"All cards assigned to {g} verified with passing evidence.", ", ".join(c[0] for c in spec["cards"] if c[3] == g))
            for g in gate_names
        ]
        _write_epic_plan(
            ep_dir,
            spec["title"],
            gates,
            [
                ("S1", "Core schemas & foundational primitives", gate_names[0]),
                ("S2", "Runtime integration & operational controls", gate_names[min(1, len(gate_names) - 1)]),
                ("S3", "Verification, benchmarks & release sign-off", gate_names[-1]),
            ],
        )

        # Cards + per-card evidence files
        table_rows: list[tuple[str, str, str, str, list[str]]] = []
        for c_idx, (cid, stage, lane, gate, ctitle, deps, d_refs, sp_refs, tags, rels) in enumerate(spec["cards"]):
            c_day = created_d + timedelta(days=min(10, c_idx + 1))
            ev_rel = _write_evidence_md(
                ep_dir,
                f"{cid}_VERIFY.md",
                cid,
                ctitle,
                spec["id"],
                f"{_fmt_date(c_day)} 16:{10 + c_idx * 4:02d}",
                f"p99 latency {4.2 + (spec['num'] + c_idx) % 9:.1f} ms · 0 errors · 100% deterministic replay",
            )
            mapped_decs = [did_map[k] for k in d_refs]
            c_path = epic_mod.new_card(
                ep,
                cid,
                ctitle,
                stage,
                lane=lane,
                gate=gate,
                owner=spec["owner"],
                depends_on=deps,
                decisions=mapped_decs,
                spec=sp_refs,
                evidence=[ev_rel],
                tags=tags,
                related=rels,
                status="done",
            )
            _rewrite_card_body_and_meta(
                c_path,
                scope=_clean_scope(ctitle, sp_refs[0]),
                acceptance=f"All unit/integration checks pass and `{ev_rel}` records reproducible verification metrics.",
                key_facts=f"Owned by `{spec['owner']}`; bound decisions: {', '.join(mapped_decs) or 'none'}.",
                history_lines=[
                    f"{_fmt_date(created_d)} 09:30 ET — created (todo).",
                    f"{_fmt_date(c_day)} 16:{10 + c_idx * 4:02d} ET — verified and marked done (`{ev_rel}`).",
                ],
                remaining="none",
                created=_fmt_date(created_d),
                updated=_fmt_date(c_day),
            )
            table_rows.append((cid, ctitle, stage, "done", tags))

        _write_master_doc(
            ep_dir,
            spec["num"],
            spec["code"],
            spec["title"],
            spec["scope"],
            table_rows,
            f"epic: {spec['id']}\ncomponent: meridian.{spec['code'].lower()}\nstatus: complete\ngates: {gate_names}\n",
            [
                f"[x] All {len(spec['cards'])} work cards verified with local evidence artifacts",
                f"[x] Append-only decisions ({len(spec['decisions'])}) recorded and cross-linked",
                "[x] Zero stale evidence verified via `epic.py stale --strict`",
            ],
        )
        _ensure_state_standing_rulings(ep_dir, standing_lines, "Project Owner")
        created_epics.append(ep_dir)

    # ------------------------------------------------------------------
    # 2. EPIC_012_FED — Active Multi-Region Federation & Mesh Routing
    # ------------------------------------------------------------------
    fed_dir = specs_root / "epics" / "EPIC_012_FED"
    fed_created = as_of - timedelta(days=19)
    epic_mod.init_epic(
        fed_dir,
        "EPIC_012_FED",
        "Multi-Region Federation & Mesh Routing",
        light=False,
        scope="Geo-aware workflow routing, regional failover leases, cross-region artifact replication, and mesh health probes.",
    )
    fed_ep = epic_mod.load_epic(fed_dir)
    _write_epic_charter(
        fed_dir,
        "EPIC_012_FED",
        "Multi-Region Federation & Mesh Routing",
        "active",
        "Geo-aware workflow routing, regional failover leases, cross-region artifact replication, and mesh health probes.",
        _fmt_date(fed_created),
        "Run Meridian agent workflows seamlessly across us-east, eu-central, and ap-northeast regions with sub-30s failover.",
        "Control-plane mesh gossip, regional placement constraints, artifact replication, and active-passive failover.",
        "Active-active multi-primary writes on the same workflow run (single-owner region pinning remains mandatory).",
        [
            "Each active workflow run has exactly one home region at any instant.",
            "Cross-region artifact sync respects tenant data-residency pins (EU/US).",
        ],
        ["012_001_FED_MESH_PROTOCOL", "012_002_FED_FAILOVER_CONTRACT"],
    )
    d12_1 = f"D-{(fed_created + timedelta(days=1)).strftime('%Y%m%d')}-01"
    d12_2 = f"D-{(fed_created + timedelta(days=4)).strftime('%Y%m%d')}-02"
    d12_3 = f"D-{(fed_created + timedelta(days=9)).strftime('%Y%m%d')}-03"
    _write_text(
        fed_ep.eos / "DECISIONS.md",
        "\n".join([
            "# Multi-Region Federation & Mesh Routing — Decisions\n",
            _decision_block(
                d12_1,
                "Single home-region pinning per workflow run",
                f"{_fmt_date(fed_created + timedelta(days=1))} 10:15",
                "Maintainer Council",
                "Pin every workflow run to a single authoritative home region with explicit lease handoff on failover.",
                "Preserves Meridian's single-owner CAS invariant without cross-ocean consensus latency.",
                standing=True,
                source="012_001_FED_MESH_PROTOCOL §1",
            ),
            _decision_block(
                d12_2,
                "Mesh gossip interval fixed at 2 seconds",
                f"{_fmt_date(fed_created + timedelta(days=4))} 14:20",
                "tomas-silva",
                "Exchange regional health digests over mTLS gossip every 2.0s.",
                "Initial baseline for 3-region mesh topology.",
                source="012_001_FED_MESH_PROTOCOL §2",
            ),
            _decision_block(
                d12_3,
                "Adaptive 1s–5s mesh gossip with phi-accrual detector",
                f"{_fmt_date(fed_created + timedelta(days=9))} 16:45",
                "Maintainer Council",
                "Replace fixed 2s gossip with an adaptive phi-accrual failure detector (1s fast probe, 5s steady-state).",
                "Eliminates false-positive regional failovers during transient WAN jitter while cutting real failover detection to 4.5s.",
                standing=True,
                supersedes=d12_2,
                source="012_002_FED_FAILOVER_CONTRACT §2",
            ),
        ]),
    )
    _write_child_spec(
        fed_dir,
        "012_001_FED_MESH_PROTOCOL",
        "Regional Mesh Gossip & Placement Protocol",
        "EPIC_012_FED",
        "Defines mTLS regional membership gossip, phi-accrual liveness thresholds, and data-residency placement constraints.",
        "class RegionLease:\n    run_id: str\n    home_region: str\n    epoch: int\n    residency_pin: str  # 'us' | 'eu' | 'ap'\n",
    )
    _write_child_spec(
        fed_dir,
        "012_002_FED_FAILOVER_CONTRACT",
        "Deterministic Regional Failover & Artifact Replication",
        "EPIC_012_FED",
        "Specifies warm standby snapshot streaming and fencing-token epoch bump during regional failover.",
        "def handoff_region(run_id: str, target_region: str, min_epoch: int) -> int:\n    return min_epoch + 1\n",
    )
    _write_epic_plan(
        fed_dir,
        "Multi-Region Federation & Mesh Routing",
        [
            ("G-FED-1", "Mesh membership & residency placement operational", "S1-01, S1-02, S1-03, S1-04"),
            ("G-FED-2", "Cross-region replication & failover routing verified", "S2-01, S2-02, S2-03, BUG-01"),
            ("G-FED-3", "Multi-region chaos certification & release", "S3-01, S3-02"),
        ],
        [
            ("S1", "Regional mesh discovery & residency routing", "G-FED-1"),
            ("S2", "Standby replication, failover & bug fixes", "G-FED-2"),
            ("S3", "Chaos failover soak & release cut", "G-FED-3"),
        ],
        [("3-region staging cutover", _fmt_date(as_of + timedelta(days=5)), "Requires G-FED-2 + zero open P0/P1 federation bugs")],
    )
    fed_ev = _write_evidence_md(
        fed_dir,
        "S1_FEDERATION_VERIFY.md",
        "S1-01..S2-01",
        "Federation mesh discovery, placement & snapshot replication tests",
        "EPIC_012_FED",
        f"{_fmt_date(as_of - timedelta(days=4))} 17:10",
        "3-region gossip convergence 1.8s p99 · residency pin violation rate 0.0%",
    )
    fed_cards_spec = [
        ("S1-01", "S1", "mesh", "G-FED-1", "done", None, None, "Implement regional mTLS mesh membership table", [], [d12_1], ["012_001_FED_MESH_PROTOCOL"], [fed_ev], ["federation", "mesh"], ["EPIC_004_WKR/S1-01", "EPIC_008_AUT/S1-03"], None),
        ("S1-02", "S1", "mesh", "G-FED-1", "done", None, None, "Build phi-accrual liveness detector & peer scoring", ["S1-01"], [d12_3], ["012_001_FED_MESH_PROTOCOL"], [fed_ev], ["federation", "reliability"], [], None),
        ("S1-03", "S1", "mesh", "G-FED-1", "done", None, None, "Enforce EU/US/AP data-residency placement pins", ["S1-01"], [d12_1], ["012_001_FED_MESH_PROTOCOL"], [fed_ev], ["residency", "compliance"], ["EPIC_008_AUT/S1-02"], None),
        ("S1-04", "S1", "mesh", "G-FED-1", "done", None, None, "Add geo-aware control-plane router middleware", ["S1-02", "S1-03"], [d12_1], ["012_001_FED_MESH_PROTOCOL"], [fed_ev], ["routing", "api"], ["EPIC_009_API/S1-02"], None),
        ("S2-01", "S2", "storage", "G-FED-2", "done", None, None, "Stream compacted run checkpoints to standby regions", ["S1-04"], [d12_1], ["012_002_FED_FAILOVER_CONTRACT"], [fed_ev], ["replication", "storage"], ["EPIC_003_STR/S2-01", "EPIC_006_MEM/S1-01"], None),
        ("S2-02", "S2", "mesh", "G-FED-2", "in_progress", None, None, "Implement deterministic epoch-bump failover handoff", ["S2-01"], [d12_1, d12_3], ["012_002_FED_FAILOVER_CONTRACT"], [], ["federation", "failover"], ["EPIC_004_WKR/S1-02", "EPIC_015_IDE/D-02"], 1),
        ("BUG-01", "BUG", "mesh", "G-FED-2", "done", "bug", "P1", "Fix stale DNS cache pinning traffic to drained eu-central edge", ["S1-04"], [d12_3], ["012_002_FED_FAILOVER_CONTRACT"], [fed_ev], ["bug", "federation", "dns"], ["EPIC_013_REL/BUG-05"], None),
        ("S2-03", "S2", "storage", "G-FED-2", "todo", None, None, "Add cross-region content-addressed artifact pull-through cache", ["S2-01"], [d12_1], ["012_002_FED_FAILOVER_CONTRACT"], [], ["caching", "memory"], ["EPIC_006_MEM/S1-01"], 2),
        ("S3-01", "S3", "qa", "G-FED-3", "todo", None, None, "Simulate full us-east region blackout & verify <30s recovery", ["S2-02", "BUG-01", "S2-03"], [d12_3], ["012_002_FED_FAILOVER_CONTRACT"], [], ["chaos", "testing"], ["EPIC_013_REL/S1-02"], None),
        ("S3-02", "S3", "release", "G-FED-3", "todo", None, None, "Publish multi-region operator deployment guide & Helm chart", ["S3-01"], [d12_1, d12_3], ["012_002_FED_FAILOVER_CONTRACT"], [], ["docs", "release"], ["EPIC_014_CRM/CRM-01"], None),
    ]
    fed_rows = []
    for cid, stage, lane, gate, st, kind, sev, ctitle, deps, decs, sps, evs, tags, rels, prio in fed_cards_spec:
        c_path = epic_mod.new_card(
            fed_ep, cid, ctitle, stage, lane=lane, gate=gate, owner="tomas-silva",
            depends_on=deps, decisions=decs, spec=sps, evidence=evs, tags=tags, related=rels,
            status="todo" if st == "in_progress" else st, kind=kind, severity=sev,
        )
        c_upd = as_of if st in ("in_progress", "todo") else as_of - timedelta(days=5)
        _rewrite_card_body_and_meta(
            c_path,
            scope=_clean_scope(ctitle, sps[0]),
            acceptance="Passes regional failover integration tests with zero split-brain lease commits.",
            key_facts=f"Gate `{gate}`; related links: {', '.join(rels) or 'none'}.",
            history_lines=[
                f"{_fmt_date(fed_created)} 10:00 ET — created.",
                f"{_fmt_date(c_upd)} 11:20 ET — status `{st}`.",
            ],
            remaining="none" if st == "done" else "Complete implementation and run regional chaos suite.",
            created=_fmt_date(fed_created),
            updated=_fmt_date(c_upd),
            priority=prio,
        )
        if st == "in_progress":
            epic_mod.claim_card(
                fed_ep,
                cid,
                agent="claude-code-mesh",
                note="Implementing fencing-token epoch bump during cross-region failover",
                branch="feat/fed-epoch-handoff",
                session_tool="claude-code",
                session_id="claude-meridian-801f-fed",
                chat_title="EPIC_012_FED S2-02 Failover Handoff",
            )
        fed_rows.append((cid, ctitle, stage, st, tags))
    _write_master_doc(
        fed_dir, 12, "FED", "Multi-Region Federation & Mesh Routing",
        "Geo-aware workflow routing, regional failover leases, and cross-region checkpoint replication.",
        fed_rows,
        "federation:\n  regions: [us-east, eu-central, ap-northeast]\n  detector: phi_accrual\n  failover_slo_seconds: 30\n",
        [
            "[x] Regional mTLS membership & residency pins verified",
            "[ ] Deterministic failover handoff (`S2-02`) merged & chaos-tested",
            "[ ] Edge DNS drain fix (`BUG-01`) verified in staging",
        ],
    )
    _ensure_state_standing_rulings(fed_dir, [f"**{d12_1}** — Single home-region pinning per workflow run", f"**{d12_3}** — Adaptive 1s–5s mesh gossip with phi-accrual detector"], "Project Owner")
    created_epics.append(fed_dir)

    # ------------------------------------------------------------------
    # 3. EPIC_013_REL — Reliability, Chaos Testing & Bug Triage Stream
    # ------------------------------------------------------------------
    rel_dir = specs_root / "reliability" / "EPIC_013_REL"
    rel_created = as_of - timedelta(days=24)
    epic_mod.init_epic(
        rel_dir,
        "EPIC_013_REL",
        "Reliability, Chaos Testing & Bug Triage",
        light=False,
        scope="First-class P0–P2 bug triage, soak testing, memory leak hunts, and post-incident reliability hardening.",
    )
    rel_ep = epic_mod.load_epic(rel_dir)
    _write_epic_charter(
        rel_dir,
        "EPIC_013_REL",
        "Reliability, Chaos Testing & Bug Triage",
        "active",
        "First-class P0–P2 bug triage, soak testing, memory leak hunts, and post-incident reliability hardening.",
        _fmt_date(rel_created),
        "Maintain >=99.95% workflow completion reliability and resolve P0/P1 regressions with regression tests before every release.",
        "Bug triage (P0–P2), automated chaos injection, memory soak runs, and post-incident guardrails.",
        "Net-new feature epics (tracked under specs/epics/).",
        [
            "Every resolved bug card must add a deterministic regression test and evidence report.",
            "Open P0 bugs preempt non-critical feature claims across all active agents.",
        ],
        ["013_001_REL_BUG_SLA", "013_002_REL_CHAOS_PLAYBOOK"],
    )
    d13_1 = f"D-{(rel_created + timedelta(days=2)).strftime('%Y%m%d')}-01"
    d13_2 = f"D-{(rel_created + timedelta(days=10)).strftime('%Y%m%d')}-02"
    _write_text(
        rel_ep.eos / "DECISIONS.md",
        "\n".join([
            "# Reliability, Chaos Testing & Bug Triage — Decisions\n",
            _decision_block(
                d13_1,
                "First-class Git-native bug cards with P0–P3 SLA",
                f"{_fmt_date(rel_created + timedelta(days=2))} 09:45",
                "Maintainer Council",
                "Track all production and staging defects as kind: bug cards with severity P0–P3 directly in EOS.",
                "Unifies bug triage, dependency blocking, and agent claiming inside one queue.",
                standing=True,
                source="013_001_REL_BUG_SLA §1",
            ),
            _decision_block(
                d13_2,
                "Mandatory 4-hour soak test before minor releases",
                f"{_fmt_date(rel_created + timedelta(days=10))} 15:10",
                "elena-kovacs",
                "Gate every minor Meridian release on a 4-hour 5,000-workflow/min chaos soak run with bounded RSS.",
                "Catches slow file-descriptor and connection-pool leaks missed by short CI runs.",
                source="013_002_REL_CHAOS_PLAYBOOK §2",
            ),
        ]),
    )
    _write_child_spec(
        rel_dir,
        "013_001_REL_BUG_SLA",
        "Bug Severity Taxonomy & Triage SLA",
        "EPIC_013_REL",
        "Defines P0 (data loss / outage), P1 (major degradation), P2 (scoped defect), and P3 (polish) triage rules.",
        "SLA_HOURS = {'P0': 4, 'P1': 24, 'P2': 120, 'P3': 336}\n",
    )
    _write_child_spec(
        rel_dir,
        "013_002_REL_CHAOS_PLAYBOOK",
        "Chaos Injection & Memory Soak Playbook",
        "EPIC_013_REL",
        "Specifies network-partition, clock-skew, and worker-kill scenarios executed before release gates.",
        "CHAOS_SCENARIOS = ['kill_worker_mid_step', 'pg_failover_5s', 'wan_packet_loss_15pct']\n",
    )
    _write_epic_plan(
        rel_dir,
        "Reliability, Chaos Testing & Bug Triage",
        [
            ("G-REL-1", "Historical P0/P1 defects resolved with regression tests", "BUG-01, BUG-02, BUG-03, S1-01"),
            ("G-REL-2", "Active P0/P1 bug queue cleared & soak harness green", "BUG-04, BUG-05, BUG-06, BUG-07, S1-02, S2-01"),
        ],
        [
            ("BUG", "First-class defect triage & hotfixes", "G-REL-2"),
            ("S1", "Chaos harness & regression instrumentation", "G-REL-1"),
            ("S2", "Release soak certification", "G-REL-2"),
        ],
    )
    rel_ev = _write_evidence_md(
        rel_dir,
        "BUG_REGRESSION_SUITE.md",
        "BUG-01..BUG-03",
        "Resolved bug regression tests & memory soak baseline",
        "EPIC_013_REL",
        f"{_fmt_date(as_of - timedelta(days=6))} 18:05",
        "0 memory growth over 4h soak · 3/3 regression suites green",
    )
    rel_cards = [
        ("BUG-01", "BUG", "storage", "G-REL-1", "done", "bug", "P0", "Fix WAL checkpoint race truncating trailing event batch", [], [d13_1], ["013_001_REL_BUG_SLA"], [rel_ev], ["bug", "storage", "p0"], ["EPIC_003_STR/S2-01"], None),
        ("BUG-02", "BUG", "workers", "G-REL-1", "done", "bug", "P1", "Prevent heartbeat goroutine leak after cancelled tool step", [], [d13_1], ["013_001_REL_BUG_SLA"], [rel_ev], ["bug", "workers", "memory-leak"], ["EPIC_004_WKR/S2-01"], None),
        ("BUG-03", "BUG", "sdk", "G-REL-1", "done", "bug", "P2", "Preserve Unicode surrogate pairs in TypeScript SSE decoder", [], [d13_1], ["013_001_REL_BUG_SLA"], [rel_ev], ["bug", "sdk", "sse"], ["EPIC_010_SDK/S2-01"], None),
        ("S1-01", "S1", "chaos", "G-REL-1", "done", None, None, "Build automated 4-hour chaos soak runner in CI", ["BUG-01", "BUG-02"], [d13_2], ["013_002_REL_CHAOS_PLAYBOOK"], [rel_ev], ["chaos", "ci"], ["EPIC_011_EVL/S1-03"], None),
        ("BUG-04", "BUG", "workers", "G-REL-2", "in_progress", "bug", "P0", "Eliminate lease double-dispatch during clock-skew recovery burst", [], [d13_1], ["013_001_REL_BUG_SLA"], [], ["bug", "p0", "leases", "concurrency"], ["EPIC_004_WKR/S1-01", "EPIC_012_FED/S2-02"], 1),
        ("BUG-05", "BUG", "api", "G-REL-2", "done", "bug", "P1", "Prevent SSE reconnect storm from saturating Postgres pool", [], [d13_1], ["013_001_REL_BUG_SLA"], [rel_ev], ["bug", "p1", "streaming", "postgres"], ["EPIC_009_API/S2-01", "EPIC_012_FED/BUG-01"], None),
        ("BUG-06", "BUG", "sandbox", "G-REL-2", "blocked", "bug", "P1", "Resolve cgroup v2 OOM-kill exit-code masking on Debian 12 kernels", [], [d13_1], ["013_001_REL_BUG_SLA"], [], ["bug", "p1", "sandbox", "linux"], ["EPIC_005_SAN/S1-02"], 3),
        ("BUG-07", "BUG", "memory", "G-REL-2", "todo", "bug", "P2", "Deduplicate repeated tool-error summaries in memory compaction", [], [d13_1], ["013_001_REL_BUG_SLA"], [], ["bug", "p2", "memory"], ["EPIC_006_MEM/S2-03"], 4),
        ("S1-02", "S1", "chaos", "G-REL-2", "todo", None, None, "Add synthetic WAN partition & DNS flap fault injector", ["S1-01"], [d13_2], ["013_002_REL_CHAOS_PLAYBOOK"], [], ["chaos", "networking"], ["EPIC_012_FED/S3-01"], 5),
        ("S2-01", "S2", "chaos", "G-REL-2", "todo", None, None, "Run v2.0 pre-release 12-hour soak & publish reliability report", ["BUG-04", "BUG-05", "S1-02"], [d13_2], ["013_002_REL_CHAOS_PLAYBOOK"], [], ["soak", "release"], ["EPIC_016_OBS/S4-01"], None),
    ]
    rel_rows = []
    for cid, stage, lane, gate, st, kind, sev, ctitle, deps, decs, sps, evs, tags, rels, prio in rel_cards:
        init_st = "todo" if st in ("in_progress", "blocked") else st
        c_path = epic_mod.new_card(
            rel_ep, cid, ctitle, stage, lane=lane, gate=gate, owner="elena-kovacs",
            depends_on=deps, decisions=decs, spec=sps, evidence=evs, tags=tags, related=rels,
            status=init_st, kind=kind, severity=sev,
        )
        c_upd = as_of if st != "done" else as_of - timedelta(days=7)
        _rewrite_card_body_and_meta(
            c_path,
            scope=f"{ctitle} — deterministic reproducer, targeted fix, and regression coverage.",
            acceptance="Reproducer fails before patch, passes 100/100 runs after patch, and CI soak remains green.",
            key_facts=f"Severity `{sev or 'task'}`; linked to {', '.join(rels) or 'none'}.",
            history_lines=[
                f"{_fmt_date(rel_created)} 11:00 ET — created.",
                f"{_fmt_date(c_upd)} 13:15 ET — status `{st}`.",
            ],
            remaining="none" if st == "done" else "Ship verified fix and close regression gate.",
            created=_fmt_date(rel_created),
            updated=_fmt_date(c_upd),
            priority=prio,
        )
        if st == "in_progress":
            epic_mod.claim_card(
                rel_ep, cid, agent="codex-sre-1",
                note="Reproducing lease double-dispatch under synthetic 4s NTP step & patching fencing check",
                branch="fix/bug-04-lease-clock-skew",
                session_tool="codex",
                session_id="codex-meridian-330b-sre",
                chat_title="P0 BUG-04 Lease Clock-Skew Fix",
            )
        elif st == "blocked":
            epic_mod.set_status(
                rel_ep, cid, "blocked", "Kernel cgroup v2 PSI vs OOM-event workaround needs Maintainer Council call",
                awaiting="owner",
                question="Drop Debian 11 kernel support (<5.19) to read memory.events directly, or keep fallback polling?",
            )
        rel_rows.append((cid, ctitle, stage, st, tags))
    _write_master_doc(
        rel_dir, 13, "REL", "Reliability, Chaos Testing & Bug Triage",
        "First-class P0–P2 bug triage, chaos testing, and release reliability gates.",
        rel_rows,
        "reliability:\n  slo_completion: 99.95%\n  p0_sla_hours: 4\n  soak_duration_hours: 12\n",
        [
            "[x] Historical P0/P1 defects (`BUG-01`..`BUG-03`) fixed with regression tests",
            "[ ] Active P0 lease clock-skew fix (`BUG-04`, claimed by `codex-sre-1`)",
            "[ ] Kernel policy decision on `BUG-06` (`awaiting: owner`)",
        ],
    )
    _ensure_state_standing_rulings(rel_dir, [f"**{d13_1}** — First-class Git-native bug cards with P0–P3 SLA"], "Project Owner")
    created_epics.append(rel_dir)

    # ------------------------------------------------------------------
    # 4. EPIC_014_CRM — Partner & Ecosystem CRM Stream
    # ------------------------------------------------------------------
    crm_dir = specs_root / "crm" / "EPIC_014_CRM"
    crm_created = as_of - timedelta(days=30)
    epic_mod.init_epic(
        crm_dir,
        "EPIC_014_CRM",
        "Partner & Ecosystem CRM",
        light=False,
        scope="Fictional cloud, telemetry, security, and design-partner outreach ledger with structured follow-up dates.",
    )
    crm_ep = epic_mod.load_epic(crm_dir)
    _write_epic_charter(
        crm_dir,
        "EPIC_014_CRM",
        "Partner & Ecosystem CRM",
        "active",
        "Fictional cloud, telemetry, security, and design-partner outreach ledger with structured follow-up dates.",
        _fmt_date(crm_created),
        "Track Meridian design partners, telemetry integrations, and cloud marketplace alliances in Git-native CRM cards.",
        "Partner onboarding, OTLP vendor interoperability, cloud marketplace co-sell, and security audits.",
        "Customer billing or PII (100% synthetic `.example` contacts).",
        [
            "Every active partner card maintains an explicit `next_due` date and `pipeline_stage`.",
            "All contacts in this showcase use strictly fictional names and `.example` domains.",
        ],
        ["014_001_CRM_PARTNER_PROGRAM"],
    )
    d14_1 = f"D-{(crm_created + timedelta(days=3)).strftime('%Y%m%d')}-01"
    d14_2 = f"D-{(crm_created + timedelta(days=14)).strftime('%Y%m%d')}-02"
    _write_text(
        crm_ep.eos / "DECISIONS.md",
        "\n".join([
            "# Partner & Ecosystem CRM — Decisions\n",
            _decision_block(
                d14_1,
                "OpenTelemetry-native partner integration tier",
                f"{_fmt_date(crm_created + timedelta(days=3))} 10:00",
                "Maintainer Council",
                "Certify observability partners strictly via standard OTLP/gRPC conformance suites rather than proprietary plugins.",
                "Keeps Meridian vendor-neutral and lowers partner maintenance cost.",
                standing=True,
                source="014_001_CRM_PARTNER_PROGRAM §1",
            ),
            _decision_block(
                d14_2,
                "7-day follow-up SLA on active design-partner pilots",
                f"{_fmt_date(crm_created + timedelta(days=14))} 13:30",
                "soren-lindqvist",
                "Surface any partner card due within 7 days or overdue inside the unified EOS Follow-Ups & Audit Queue.",
                "Prevents partner feedback loops from stalling silently between engineering sprints.",
                source="014_001_CRM_PARTNER_PROGRAM §2",
            ),
        ]),
    )
    _write_child_spec(
        crm_dir,
        "014_001_CRM_PARTNER_PROGRAM",
        "Meridian Design Partner & Ecosystem Integration Guide",
        "EPIC_014_CRM",
        "Outlines partner tiers (Design Partner, Cloud Host, Telemetry Vendor, Security Auditor) and certification milestones.",
        "PARTNER_TIERS = ['design_partner', 'cloud_provider', 'telemetry_vendor', 'security_auditor']\n",
    )
    _write_epic_plan(
        crm_dir,
        "Partner & Ecosystem CRM",
        [("G-CRM-1", "Initial design-partner cohort onboarded on Meridian v2", "CRM-01..CRM-09")],
        [("CRM", "Standing partner & ecosystem outreach ledger", "G-CRM-1")],
    )
    crm_ev = _write_evidence_md(
        crm_dir,
        "CRM-09_CERT_REPORT.md",
        "CRM-09",
        "Sable Systems OTLP v1 conformance sign-off",
        "EPIC_014_CRM",
        f"{_fmt_date(as_of - timedelta(days=8))} 15:00",
        "100% OTLP trace + metrics schema compatibility verified",
    )
    crm_entries = [
        # 2 Overdue (-5d, -2d)
        ("CRM-01", "Northwind Cloud — Multi-Region Marketplace Listing", "cloud_provider", "Hannah Park <hannah@northwind.example>", "Northwind Cloud", "negotiating", -12, -5, "todo", ["cloud", "federation", "marketplace"], ["EPIC_012_FED/S3-02"], []),
        ("CRM-02", "Cobalt Telemetry — OTLP Span Flamegraph Interop", "telemetry_vendor", "Mateo Ruiz <mateo@cobalt-telemetry.example>", "Cobalt Telemetry", "pilot_active", -9, -2, "todo", ["observability", "otlp", "partner"], ["EPIC_016_OBS/S2-02", "EPIC_016_OBS/S3-03"], []),
        # 2 Upcoming <=7d (+1d, +4d)
        ("CRM-03", "Vellum Labs — 50-Agent Research Swarm Pilot", "design_partner", "Liam Patel <liam@vellum-labs.example>", "Vellum Labs", "call_scheduled", -4, 1, "todo", ["design-partner", "agents", "sdk"], ["EPIC_010_SDK/S3-03", "EPIC_016_OBS/S2-01"], []),
        ("CRM-04", "Alder Data — Parquet Cold-Tier Warehouse Connector", "telemetry_vendor", "Owen Brooks <owen@alder-data.example>", "Alder Data", "technical_review", -3, 4, "todo", ["storage", "parquet", "observability"], ["EPIC_016_OBS/S2-05"], []),
        # 4 Later (+10d..+24d) + 1 Done
        ("CRM-05", "Helios Compute — Warm MicroVM Pool Benchmark", "cloud_provider", "Clara Sato <clara@helios-compute.example>", "Helios Compute", "evaluating", -5, 11, "todo", ["infrastructure", "sandbox", "gpu"], ["EPIC_005_SAN/S3-02", "EPIC_013_REL/BUG-06"], []),
        ("CRM-06", "Kestrel Security — Sandbox Escape External Audit", "security_auditor", "Nadia Osei <nadia@kestrel-sec.example>", "Kestrel Security", "awaiting_reply", -8, 14, "todo", ["security", "audit", "sandbox"], ["EPIC_005_SAN/S3-01", "EPIC_008_AUT/S3-01"], []),
        ("CRM-07", "Linden Research — Open Eval Dataset Co-Publication", "design_partner", "Dr. Samira Haddad <samira@linden-research.example>", "Linden Research", "drafting_mou", -6, 18, "todo", ["evals", "research", "benchmarks"], ["EPIC_011_EVL/S3-01"], []),
        ("CRM-08", "Cinder Edge — WebAssembly Edge Worker Preview", "design_partner", "Jonas Berg <jonas@cinder-edge.example>", "Cinder Edge", "watching", -10, 24, "todo", ["edge", "wasm", "future"], ["EPIC_015_IDE/D-05"], []),
        ("CRM-09", "Sable Systems — OTLP v1 Reference Integration", "telemetry_vendor", "Tessa Alverez <tessa@sable-systems.example>", "Sable Systems", "certified", -14, -8, "done", ["observability", "certified"], ["EPIC_016_OBS/S1-01"], [crm_ev]),
    ]
    crm_rows = []
    for cid, ctitle, etype, contact, org, pstage, lt_off, due_off, st, tags, rels, evs in crm_entries:
        lt_str = _fmt_date(as_of + timedelta(days=lt_off))
        due_str = _fmt_date(as_of + timedelta(days=due_off))
        c_path = epic_mod.new_card(
            crm_ep, cid, ctitle, "CRM", lane="ecosystem", gate="G-CRM-1", owner="soren-lindqvist",
            decisions=[d14_1, d14_2], spec=["014_001_CRM_PARTNER_PROGRAM"], evidence=evs,
            tags=tags, related=rels, status=st,
            entity_type=etype, contact=contact, org=org, account="partnerships@meridian-oss.example",
            pipeline_stage=pstage, last_touch=lt_str, next_due=due_str,
            external_refs=[f"https://{org.lower().replace(' ', '-')}.example/meridian-pilot"],
        )
        _rewrite_card_body_and_meta(
            c_path,
            scope=f"Coordinate {ctitle} with {contact} ({org}); current pipeline stage: `{pstage}`.",
            acceptance="Complete technical sign-off, document integration notes, and update next follow-up date.",
            key_facts=f"Org: {org}; last touch: {lt_str}; next due: {due_str}.",
            history_lines=[
                f"{_fmt_date(crm_created)} 09:00 ET — opened partner record.",
                f"{lt_str} 14:00 ET — synced on integration milestones ({pstage}).",
            ],
            remaining="none" if st == "done" else f"Follow up with {org} by {due_str}.",
            created=_fmt_date(crm_created),
            updated=lt_str,
        )
        crm_rows.append((cid, ctitle, "CRM", st, tags))
    _write_master_doc(
        crm_dir, 14, "CRM", "Partner & Ecosystem CRM",
        "Fictional partner, telemetry vendor, and cloud provider outreach ledger.",
        crm_rows,
        "crm:\n  account: partnerships@meridian-oss.example\n  followup_window_days: 7\n  fictional_domain: .example\n",
        [
            "[x] Standard OTLP partner conformance rubric published (`D-20261106-01`)",
            "[ ] Clear 3 overdue partner follow-ups (`CRM-01`, `CRM-02`, `CRM-03`)",
            "[ ] Complete 4 upcoming 7-day partner syncs (`CRM-04`..`CRM-07`)",
        ],
    )
    _ensure_state_standing_rulings(crm_dir, [f"**{d14_1}** — OpenTelemetry-native partner integration tier"], "Project Owner")
    created_epics.append(crm_dir)

    # ------------------------------------------------------------------
    # 5. EPIC_015_IDE — Deferred Ideas Backlog (stage: D + 2 promoted moved)
    # ------------------------------------------------------------------
    ide_dir = specs_root / "deferred" / "EPIC_015_IDE"
    ide_created = as_of - timedelta(days=45)
    epic_mod.init_epic(
        ide_dir,
        "EPIC_015_IDE",
        "Meridian Deferred Ideas Backlog",
        light=False,
        scope="Tagged future proposals, research spikes, and promoted ideas tracked with `stage: D` and `moved_to` pointers.",
    )
    ide_ep = epic_mod.load_epic(ide_dir)
    _write_epic_charter(
        ide_dir,
        "EPIC_015_IDE",
        "Meridian Deferred Ideas Backlog",
        "active",
        "Tagged future proposals, research spikes, and promoted ideas tracked with `stage: D` and `moved_to` pointers.",
        _fmt_date(ide_created),
        "Capture high-leverage post-milestone ideas durably without derailing active release epics.",
        "Deferred ideas (`status: deferred`, `stage: D`) and promoted idea audit trails (`status: moved`, `moved_to:`).",
        "Active sprint execution (promoted ideas move into an active epic under specs/epics/).",
        [
            "When an idea is promoted, set `status: moved`, populate `moved_to`, and update the Master Ideas Catalog table in the same turn.",
            "Tag every deferred idea with at least two searchable domain tags.",
        ],
        ["015_001_IDE_PROMOTION_POLICY"],
    )
    d15_1 = f"D-{(ide_created + timedelta(days=2)).strftime('%Y%m%d')}-01"
    d15_2 = f"D-{(as_of - timedelta(days=9)).strftime('%Y%m%d')}-02"
    _write_text(
        ide_ep.eos / "DECISIONS.md",
        "\n".join([
            "# Meridian Deferred Ideas Backlog — Decisions\n",
            _decision_block(
                d15_1,
                "Require promoted ideas to keep immutable moved_to pointers",
                f"{_fmt_date(ide_created + timedelta(days=2))} 11:00",
                "Maintainer Council",
                "Never delete promoted ideas; transition them to status: moved with a verified moved_to target.",
                "Preserves full Knowledge Graph lineage from initial proposal to shipped epic card.",
                standing=True,
                source="015_001_IDE_PROMOTION_POLICY §1",
            ),
            _decision_block(
                d15_2,
                "Promote D-01 and D-02 into Observability v2 and Federation epics",
                f"{_fmt_date(as_of - timedelta(days=9))} 16:00",
                "Maintainer Council",
                "Promote live topology streaming (D-01) into EPIC_016_OBS/S2-01 and epoch failover handoff (D-02) into EPIC_012_FED/S2-02.",
                "Both capabilities unblocked partner pilots and v2.0 release criteria.",
                source="015_000_IDE_MASTER_ORCHESTRATION",
            ),
        ]),
    )
    _write_child_spec(
        ide_dir,
        "015_001_IDE_PROMOTION_POLICY",
        "Idea Capture, Tagging & Promotion Protocol",
        "EPIC_015_IDE",
        "Explains how Horizon H1/H2/H3 ideas are triaged quarterly and promoted into active build epics.",
        "HORIZONS = {'H1': 'Next Release', 'H2': '2-3 Quarters', 'H3': 'Exploratory Research'}\n",
    )
    _write_epic_plan(
        ide_dir,
        "Meridian Deferred Ideas Backlog",
        [("G-IDE-Q1", "Quarterly idea triage & promotion review", "D-01..D-12")],
        [("D", "Deferred ideas & promoted pointers", "G-IDE-Q1")],
    )
    ideas_list = [
        ("D-01", "Live Topology Graph Stream API for Multi-Agent Swarms", "H1", "moved", "EPIC_016_OBS/S2-01", ["observability", "topology", "streaming"], ["EPIC_016_OBS/S2-01"]),
        ("D-02", "Deterministic Cross-Region Epoch Failover Handoff", "H1", "moved", "EPIC_012_FED/S2-02", ["federation", "failover", "leases"], ["EPIC_012_FED/S2-02"]),
        ("D-03", "Speculative Parallel Branch Execution with Cost Guard", "H2", "deferred", None, ["scheduler", "performance", "cost"], ["EPIC_002_DAG/S1-03"]),
        ("D-04", "Zero-Copy Arrow Flight Artifact Bus for Large Tensors", "H2", "deferred", None, ["memory", "arrow", "performance"], ["EPIC_006_MEM/S1-01"]),
        ("D-05", "WebAssembly Edge Worker Runtime for Sub-5ms Cold Starts", "H2", "deferred", None, ["edge", "wasm", "sandbox"], ["EPIC_005_SAN/S3-02", "EPIC_014_CRM/CRM-08"]),
        ("D-06", "Differential Privacy Scrubber for Shared Eval Datasets", "H2", "deferred", None, ["privacy", "evals", "security"], ["EPIC_011_EVL/S1-01", "EPIC_005_SAN/S2-01"]),
        ("D-07", "Rust Native Core Binding for High-Frequency Step Dispatch", "H3", "deferred", None, ["rust", "runtime", "performance"], ["EPIC_001_COR/S2-01"]),
        ("D-08", "Visual Time-Travel Replay Scrubbing in Dashboard UI", "H2", "deferred", None, ["dx", "observability", "replay"], ["EPIC_016_OBS/S3-01", "EPIC_010_SDK/S2-02"]),
        ("D-09", "Declarative Cost-Budget Auto-Downgrade Model Router", "H1", "deferred", None, ["cost", "routing", "models"], ["EPIC_007_RET/S1-03"]),
        ("D-10", "Cryptographic Hardware Attestation for Confidential Sandboxes", "H3", "deferred", None, ["security", "tee", "compliance"], ["EPIC_005_SAN/S1-01", "EPIC_008_AUT/S2-02"]),
        ("D-11", "Kubernetes Custom Resource Operator (MeridianCluster CRD)", "H2", "deferred", None, ["kubernetes", "ops", "federation"], ["EPIC_012_FED/S3-02"]),
        ("D-12", "Autonomous Chaos Monkey for Staging Swarm Canaries", "H2", "deferred", None, ["chaos", "reliability", "agents"], ["EPIC_013_REL/S1-02"]),
    ]
    ide_catalog_rows = []
    for idx, (cid, ctitle, horizon, st, moved_target, tags, rels) in enumerate(ideas_list):
        c_day = ide_created + timedelta(days=idx * 3 + 1)
        c_path = epic_mod.new_card(
            ide_ep, cid, ctitle, "D", lane="backlog", gate="G-IDE-Q1", owner="mira-chen",
            decisions=[d15_1] + ([d15_2] if st == "moved" else []),
            spec=["015_001_IDE_PROMOTION_POLICY"], evidence=[], tags=tags, related=rels,
            status="deferred",
        )
        _rewrite_card_body_and_meta(
            c_path,
            scope=f"[{horizon}] Proposal: {ctitle}. Evaluate impact on throughput, safety, and operator ergonomics.",
            acceptance="Either promote into an approved epic with `moved_to:` or archive with explicit rationale.",
            key_facts=f"Horizon: `{horizon}`; tags: {', '.join(tags)}.",
            history_lines=[f"{_fmt_date(c_day)} 10:30 ET — captured in Meridian Deferred Ideas Backlog."],
            remaining="Promoted to active epic." if st == "moved" else f"Review at next {horizon} roadmap council.",
            created=_fmt_date(c_day),
            updated=_fmt_date(as_of - timedelta(days=9) if st == "moved" else c_day),
        )
        if st == "moved" and moved_target:
            epic_mod.set_status(
                ide_ep, cid, "moved", f"Promoted into {moved_target} per {d15_2}",
                moved_to=moved_target,
            )
        ide_catalog_rows.append((cid, ctitle, horizon, st, moved_target or "—", tags))

    master_ide_md = "\n".join([
        "# 015_000_IDE — Meridian Deferred Ideas Catalog",
        "",
        "> Single searchable catalog of deferred proposals (`stage: D`) and promoted ideas (`status: moved` with `moved_to:` pointers).",
        "",
        "## Master Ideas Catalog",
        "",
        "| Card ID | Proposal | Horizon | Status | Promoted / Target | Tags |",
        "| --- | --- | --- | --- | --- | --- |",
        *[
            f"| `{cid}` | {ctitle} | {hor} | `{st}` | `{tgt}` | {', '.join(f'`{t}`' for t in tags)} |"
            for cid, ctitle, hor, st, tgt, tags in ide_catalog_rows
        ],
        "",
        "## Promotion Workflow",
        "",
        "```sh",
        "python3 framework/epic.py status D-09 moved --moved-to EPIC_017_RTR/S1-01 --note \"Promoted for v2.1\" --epic specs/deferred/EPIC_015_IDE",
        "```",
        "",
        "## Quarterly Review Checklist",
        "",
        "- [x] Reconcile `D-01` (`EPIC_016_OBS/S2-01`) and `D-02` (`EPIC_012_FED/S2-02`) promoted pointers",
        "- [ ] Score `H1`/`H2` proposals against design-partner pilot requests (`EPIC_014_CRM`)",
        "",
    ])
    _write_text(ide_dir / "015_000_IDE_MASTER_ORCHESTRATION.md", master_ide_md)
    _ensure_state_standing_rulings(ide_dir, [f"**{d15_1}** — Require promoted ideas to keep immutable moved_to pointers"], "Project Owner")
    created_epics.append(ide_dir)

    # ------------------------------------------------------------------
    # 6. EPIC_016_OBS — Flagship Active Latest Epic (Observability v2)
    # ------------------------------------------------------------------
    obs_dir = specs_root / "epics" / "EPIC_016_OBS"
    obs_created = as_of - timedelta(days=12)
    epic_mod.init_epic(
        obs_dir,
        "EPIC_016_OBS",
        "Distributed Tracing, Live Topology & Observability v2",
        light=False,
        scope="OpenTelemetry span ingestion, live multi-agent topology streaming, adaptive tail sampling, cost flamegraphs, and SLO burn-rate alerts.",
    )
    obs_ep = epic_mod.load_epic(obs_dir)
    _write_epic_charter(
        obs_dir,
        "EPIC_016_OBS",
        "Distributed Tracing, Live Topology & Observability v2",
        "active",
        "OpenTelemetry span ingestion, live multi-agent topology streaming, adaptive tail sampling, cost flamegraphs, and SLO burn-rate alerts.",
        _fmt_date(obs_created),
        "Give Meridian operators real-time visibility into 10,000+ spans/sec across multi-agent DAGs with sub-2% overhead and strict PII redaction.",
        "OTLP span pipeline, live topology SSE graph, cost attribution flamegraphs, tail-sampling evaluator, retention pipeline, and SLO alerts.",
        "Custom proprietary telemetry agents (Meridian emits and consumes standard OpenTelemetry OTLP exclusively).",
        [
            "Zero unredacted prompts, tokens, or secrets may enter any span attribute or exported OTLP batch.",
            "All tail-sampling policies must retain 100% of error, P0/P1, and >p99 latency traces.",
            "Observability pipeline backpressure must never block or fail workflow execution steps.",
        ],
        ["016_001_OBS_TRACING_SCHEMA", "016_002_OBS_SAMPLING_AND_RETENTION"],
    )
    d16_1 = f"D-{(obs_created + timedelta(days=1)).strftime('%Y%m%d')}-01"
    d16_2 = f"D-{(obs_created + timedelta(days=3)).strftime('%Y%m%d')}-02"
    d16_3 = f"D-{(obs_created + timedelta(days=5)).strftime('%Y%m%d')}-03"
    d16_4 = f"D-{(obs_created + timedelta(days=7)).strftime('%Y%m%d')}-04"
    d16_5 = f"D-{(obs_created + timedelta(days=10)).strftime('%Y%m%d')}-05"
    d16_6 = f"D-{(obs_created + timedelta(days=11)).strftime('%Y%m%d')}-06"
    _write_text(
        obs_ep.eos / "DECISIONS.md",
        "\n".join([
            "# Distributed Tracing, Live Topology & Observability v2 — Decisions\n",
            _decision_block(
                d16_1,
                "Standardize on OpenTelemetry OTLP/gRPC semantic conventions",
                f"{_fmt_date(obs_created + timedelta(days=1))} 09:40",
                "Maintainer Council",
                "Emit every workflow run, DAG step, tool sandbox, and model call as standard OTLP spans with meridian.* attributes.",
                "Guarantees out-of-the-box compatibility with external telemetry vendors and zero proprietary collector lock-in.",
                standing=True,
                source="016_001_OBS_TRACING_SCHEMA §1",
            ),
            _decision_block(
                d16_2,
                "Non-blocking bounded ring buffer for span emission",
                f"{_fmt_date(obs_created + timedelta(days=3))} 11:25",
                "mira-chen",
                "Use a 64k-span bounded lock-free ring buffer with drop-oldest backpressure and dropped_spans counter.",
                "Protects workflow latency SLOs if a downstream collector stalls.",
                standing=True,
                source="016_001_OBS_TRACING_SCHEMA §2",
            ),
            _decision_block(
                d16_3,
                "Fixed 10% head-based sampling for non-error traces",
                f"{_fmt_date(obs_created + timedelta(days=5))} 14:10",
                "devon-okafor",
                "Sample 10% of incoming traces at root creation while retaining 100% of traces marked debug.",
                "Initial storage-cost containment proposal prior to tail-sampling prototype.",
                source="016_002_OBS_SAMPLING_AND_RETENTION §1",
            ),
            _decision_block(
                d16_4,
                "Adaptive tail-sampling retaining 100% of error & p99 traces",
                f"{_fmt_date(obs_created + timedelta(days=7))} 16:30",
                "Maintainer Council",
                "Replace 10% head-based sampling with a 15-second tail-sampling window retaining 100% of failed, retried, or >p99 traces and 5% of nominal runs.",
                "Head-based sampling dropped 90% of intermittent retry failures; tail sampling keeps every actionable trace at 40% lower storage cost.",
                standing=True,
                supersedes=d16_3,
                source="016_002_OBS_SAMPLING_AND_RETENTION §2",
            ),
            _decision_block(
                d16_5,
                "Inline token-cost & latency attribution on every LLM span",
                f"{_fmt_date(obs_created + timedelta(days=10))} 10:50",
                "priya-nair",
                "Attach normalized input_tokens, output_tokens, cached_tokens, and estimated_usd_micros directly to step spans.",
                "Powers real-time cost flamegraphs without joining separate billing tables.",
                source="016_001_OBS_TRACING_SCHEMA §3",
            ),
            _decision_block(
                d16_6,
                "Pre-ingestion deterministic PII redaction before hot/cold write",
                f"{_fmt_date(obs_created + timedelta(days=11))} 15:15",
                "Maintainer Council",
                "Execute tenant-configurable PII & secret scrubbing inside the collector before ClickHouse or Parquet persistence.",
                "Reuses EPIC_005_SAN redaction rules so sensitive data never reaches cold storage.",
                standing=True,
                source="016_002_OBS_SAMPLING_AND_RETENTION §3",
            ),
        ]),
    )
    _write_child_spec(
        obs_dir,
        "016_001_OBS_TRACING_SCHEMA",
        "OTLP Span Schema, Ring Buffer & Cost Attribution",
        "EPIC_016_OBS",
        "Defines Meridian's OpenTelemetry attribute taxonomy, non-blocking ring buffer sizing, and live topology SSE delta frames.",
        """@dataclass(frozen=True)
class MeridianSpan:
    trace_id: str
    span_id: str
    run_id: str
    step_id: str
    tenant_id: str
    duration_ms: float
    usd_micros: int
    status: Literal["ok", "error", "retried"]
""",
    )
    _write_child_spec(
        obs_dir,
        "016_002_OBS_SAMPLING_AND_RETENTION",
        "Adaptive Tail-Sampling, PII Redaction & Tiered Retention",
        "EPIC_016_OBS",
        "Specifies 15-second trace assembly buffers, tail-sampling rules, pre-write PII redaction, and hot/cold Parquet tiering.",
        """SAMPLING_POLICY = {
    "error_or_retry_rate": 1.00,
    "slow_p99_rate": 1.00,
    "nominal_baseline_rate": 0.05,
    "assembly_window_seconds": 15,
}
""",
    )
    _write_epic_plan(
        obs_dir,
        "Distributed Tracing, Live Topology & Observability v2",
        [
            ("G-OBS-1", "Span schema, ring buffer & metric projector complete", "S1-01, S1-02, S1-03"),
            ("G-OBS-2", "Live topology stream, flamegraphs, tail-sampling & retention complete", "S2-01, S2-02, S2-03, BUG-01, S2-04, S2-05"),
            ("G-OBS-3", "Topology diff, SLO burn-rate alerts & external OTLP export ready", "S3-01, S3-02, S3-03"),
            ("G-OBS-4", "10k-span/s load certification & v2.0 release gate passed", "S4-01, S4-02"),
        ],
        [
            ("S1", "Core OTLP schema, collector ring buffer & state projector", "G-OBS-1"),
            ("S2", "Streaming topology, flamegraphs, sampling, retention & bug fixes", "G-OBS-2"),
            ("S3", "Regression diffing, SLO burn-rate alerts & external OTLP export", "G-OBS-3"),
            ("S4", "Load certification & v2.0 production rollout", "G-OBS-4"),
        ],
        [
            ("Observability v2 beta preview", _fmt_date(as_of + timedelta(days=6)), "Requires G-OBS-2 + BUG-01 resolved"),
            ("Meridian v2.0 GA release cut", _fmt_date(as_of + timedelta(days=14)), "Requires G-OBS-4 sign-off"),
        ],
    )
    obs_ev = _write_evidence_md(
        obs_dir,
        "S1_FOUNDATION_VERIFICATION.md",
        "S1-01..S1-03",
        "OTLP span schema, 64k ring buffer & live state projector benchmarks",
        "EPIC_016_OBS",
        f"{_fmt_date(as_of - timedelta(days=3))} 17:40",
        "14,800 spans/s single-node ingest · 0.9% runtime overhead · 0 dropped spans under burst",
    )

    obs_cards_spec = [
        ("S1-01", "S1", "ingest", "G-OBS-1", "done", None, None, "Define OTLP span schema & W3C trace context propagation", [], [d16_1, d16_5], ["016_001_OBS_TRACING_SCHEMA"], [obs_ev], ["observability", "otlp", "schema"], ["EPIC_001_COR/S2-03", "EPIC_014_CRM/CRM-09"], None, None),
        ("S1-02", "S1", "ingest", "G-OBS-1", "done", None, None, "Build lock-free 64k ring buffer & batch span collector", ["S1-01"], [d16_2], ["016_001_OBS_TRACING_SCHEMA"], [obs_ev], ["observability", "performance", "collector"], ["EPIC_004_WKR/S2-03"], None, None),
        ("S1-03", "S1", "ingest", "G-OBS-1", "done", None, None, "Implement live agent run state projector & metric aggregator", ["S1-01", "S1-02"], [d16_1, d16_5], ["016_001_OBS_TRACING_SCHEMA"], [obs_ev], ["observability", "metrics"], ["EPIC_003_STR/S1-03"], None, None),
        ("S2-01", "S2", "topology", "G-OBS-2", "in_progress", None, None, "Build live topology graph stream API & backpressure controls", ["S1-03"], [d16_1, d16_2], ["016_001_OBS_TRACING_SCHEMA"], [], ["topology", "streaming", "api"], ["EPIC_009_API/S2-01", "EPIC_015_IDE/D-01", "EPIC_014_CRM/CRM-04"], 1, ("antigravity-obs-1", "antigravity", "conv-meridian-941a-obs", "feat/obs-topology-stream", "EPIC_016_OBS S2-01 Topology Stream")),
        ("S2-02", "S2", "ui", "G-OBS-2", "in_progress", None, None, "Implement span waterfall & token-cost attribution flamegraph", ["S1-03"], [d16_5], ["016_001_OBS_TRACING_SCHEMA"], [], ["flamegraph", "cost", "ui"], ["EPIC_014_CRM/CRM-02", "EPIC_011_EVL/S1-03"], 2, ("claude-code-ui-2", "claude-code", "claude-meridian-482c-flame", "feat/obs-cost-flamegraph", "EPIC_016_OBS S2-02 Cost Flamegraph")),
        ("S2-03", "S2", "sampling", "G-OBS-2", "in_progress", None, None, "Implement adaptive 15s tail-sampling policy evaluator", ["S1-02"], [d16_4], ["016_002_OBS_SAMPLING_AND_RETENTION"], [], ["sampling", "collector", "performance"], ["EPIC_007_RET/S1-01"], 3, ("cursor-agent-3", "cursor", "cursor-meridian-719e-sample", "feat/obs-tail-sampling", "EPIC_016_OBS S2-03 Tail Sampling")),
        ("BUG-01", "BUG", "ingest", "G-OBS-2", "todo", "bug", "P1", "Fix trace-ID propagation drop across gRPC retry boundaries", ["S1-02"], [d16_1], ["016_001_OBS_TRACING_SCHEMA"], [], ["bug", "p1", "grpc", "tracing"], ["EPIC_009_API/S2-02", "EPIC_007_RET/S1-02"], 1, None),
        ("S2-04", "S2", "privacy", "G-OBS-2", "todo", None, None, "Wire pre-ingestion tenant PII redaction & secret scrubbing", ["S1-03"], [d16_6], ["016_002_OBS_SAMPLING_AND_RETENTION"], [], ["privacy", "security", "redaction"], ["EPIC_005_SAN/S2-01", "EPIC_008_AUT/S1-02"], 2, None),
        ("S2-05", "S2", "storage", "G-OBS-2", "blocked", None, None, "Configure cold-tier Parquet compaction & object-store TTL", ["S1-03"], [d16_4, d16_6], ["016_002_OBS_SAMPLING_AND_RETENTION"], [], ["storage", "parquet", "retention"], ["EPIC_003_STR/S2-03", "EPIC_014_CRM/CRM-06"], 3, ("owner", "Approve 7-day hot ClickHouse retention + 90-day S3 Parquet cold tier, or keep 14-day hot default?")),
        ("S3-01", "S3", "ui", "G-OBS-3", "todo", None, None, "Build interactive topology diff & latency regression highlighter", ["S2-01", "S2-02"], [d16_5], ["016_001_OBS_TRACING_SCHEMA"], [], ["topology", "evals", "ui"], ["EPIC_011_EVL/S2-02", "EPIC_015_IDE/D-08"], None, None),
        ("S3-02", "S3", "alerts", "G-OBS-3", "todo", None, None, "Implement multi-window SLO burn-rate alerting & runbook links", ["S2-02", "S2-03", "BUG-01"], [d16_4], ["016_002_OBS_SAMPLING_AND_RETENTION"], [], ["alerts", "slo", "ops"], ["EPIC_013_REL/S1-01"], None, None),
        ("S3-03", "S3", "export", "G-OBS-3", "blocked", None, None, "Add tenant external OTLP export allowlist & webhook signing", ["S2-04", "S2-05"], [d16_1, d16_6], ["016_002_OBS_SAMPLING_AND_RETENTION"], [], ["otlp", "security", "export"], ["EPIC_008_AUT/S2-02", "EPIC_014_CRM/CRM-02"], None, ("owner", "Require mTLS client certs for external tenant OTLP exporters in v2.0, or support bearer tokens first?")),
        ("S4-01", "S4", "qa", "G-OBS-4", "todo", None, None, "Execute chaos fault-injection & 10k-span/s load certification", ["S3-01", "S3-02", "S3-03"], [d16_2, d16_4], ["016_002_OBS_SAMPLING_AND_RETENTION"], [], ["chaos", "benchmark", "qa"], ["EPIC_013_REL/S2-01"], None, None),
        ("S4-02", "S4", "release", "G-OBS-4", "todo", None, None, "Observability v2 release gate, migration guide & GA rollout", ["S4-01"], [d16_1, d16_4, d16_6], ["016_001_OBS_TRACING_SCHEMA"], [], ["release", "docs"], ["EPIC_012_FED/S3-02"], None, None),
    ]

    obs_rows = []
    for cid, stage, lane, gate, st, kind, sev, ctitle, deps, decs, sps, evs, tags, rels, prio, extra in obs_cards_spec:
        init_st = "todo" if st in ("in_progress", "blocked") else st
        c_path = epic_mod.new_card(
            obs_ep, cid, ctitle, stage, lane=lane, gate=gate, owner="mira-chen",
            depends_on=deps, decisions=decs, spec=sps, evidence=evs, tags=tags, related=rels,
            status=init_st, kind=kind, severity=sev,
        )
        c_upd = as_of if st != "done" else as_of - timedelta(days=3)
        _rewrite_card_body_and_meta(
            c_path,
            scope=_clean_scope(ctitle, sps[0]),
            acceptance="Meets <2% runtime overhead target, passes OTLP schema validation, and keeps zero PII leakage.",
            key_facts=f"Gate `{gate}`; decisions: {', '.join(decs)}; related: {', '.join(rels) or 'none'}.",
            history_lines=[
                f"{_fmt_date(obs_created)} 10:00 ET — created.",
                f"{_fmt_date(c_upd)} 13:45 ET — transitioned to `{st}`.",
            ],
            remaining="none" if st == "done" else "Complete implementation, benchmarks, and verifier sign-off.",
            created=_fmt_date(obs_created),
            updated=_fmt_date(c_upd),
            priority=prio,
        )
        if st == "in_progress" and extra is not None:
            ag_name, s_tool, s_id, br, c_title = extra
            epic_mod.claim_card(
                obs_ep, cid, agent=ag_name,
                note=f"Claimed via {s_tool} for parallel Stage S2 execution",
                branch=br,
                session_tool=s_tool,
                session_id=s_id,
                chat_title=c_title,
            )
        elif st == "blocked" and extra is not None:
            who, qtxt = extra
            epic_mod.set_status(
                obs_ep, cid, "blocked", "Awaiting Maintainer Council architectural sign-off",
                awaiting=who, question=qtxt,
            )
        obs_rows.append((cid, ctitle, stage, st, tags))

    # Pending Owner Inbox directive in EPIC_016_OBS
    epic_mod.append_owner_inbox(
        obs_ep,
        message="Prioritize BUG-01 (gRPC retry trace-ID propagation) ahead of S2-04 so retry traces are clean before the 10k-span/s load certification.",
        kind="directive",
        card_id="BUG-01",
    )

    _write_master_doc(
        obs_dir,
        16,
        "OBS",
        "Distributed Tracing, Live Topology & Observability v2",
        "OpenTelemetry OTLP span ingestion, live multi-agent topology streaming, adaptive tail sampling, cost flamegraphs, and SLO alerting.",
        obs_rows,
        """observability_v2:
  protocol: otlp-grpc-v1        # 64k non-blocking ring buffer
  tail_sampling: { window_s: 15, errors: 1.0, p99_slow: 1.0, baseline: 0.05 }
  redaction: pre_ingestion_strict
  slo_target_spans_per_sec: 10000
""",
        [
            "[x] Stage S1 foundation (`S1-01`..`S1-03`) verified at 14,800 spans/s (`evidence/S1_FOUNDATION_VERIFICATION.md`)",
            "[ ] Stage S2 parallel workers (`S2-01` Antigravity, `S2-02` Claude Code, `S2-03` Cursor) complete & merged",
            "[ ] Resolve `BUG-01` (P1 gRPC retry trace-ID drop) & Maintainer Council decisions on `S2-05` and `S3-03`",
            "[ ] Pass Gate `G-OBS-4` 10k-span/s chaos load certification (`S4-01` -> `S4-02`)",
        ],
    )
    _ensure_state_standing_rulings(
        obs_dir,
        [
            f"**{d16_1}** — Standardize on OpenTelemetry OTLP/gRPC semantic conventions",
            f"**{d16_2}** — Non-blocking bounded ring buffer for span emission",
            f"**{d16_4}** — Adaptive tail-sampling retaining 100% of error & p99 traces",
            f"**{d16_6}** — Pre-ingestion deterministic PII redaction before hot/cold write",
        ],
        "Project Owner",
    )
    created_epics.append(obs_dir)

    # ------------------------------------------------------------------
    # 7. specs/EOS_HOME.md
    # ------------------------------------------------------------------
    _write_text(
        specs_root / "EOS_HOME.md",
        f"""# Meridian — EOS Home

> Synthetic EOS Showcase Repository for **Meridian** (Distributed AI Workflow & Agent Orchestration Engine).

## Active Epics & Streams

- **Flagship Active Epic:** `specs/epics/EPIC_016_OBS` — Distributed Tracing, Live Topology & Observability v2 (3 active multi-IDE agent locks, 2 ready, 2 awaiting owner, 1 P1 bug)
- **Active Federation Epic:** `specs/epics/EPIC_012_FED` — Multi-Region Federation & Mesh Routing
- **Reliability & Bug Triage:** `specs/reliability/EPIC_013_REL` — Open P0–P2 defect queue & chaos soak runs
- **Partner & Ecosystem CRM:** `specs/crm/EPIC_014_CRM` — Design-partner & telemetry vendor follow-ups
- **Deferred Ideas Backlog:** `specs/deferred/EPIC_015_IDE` — Tagged post-milestone proposals & promoted pointers

## Launch Live Dashboard

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```
""",
    )

    # ------------------------------------------------------------------
    # 7b. Synthetic Cross-Session Board & Presence Fixture (eos/demo_board.json)
    # ------------------------------------------------------------------
    import json as _json

    day_iso = _fmt_date(as_of)
    demo_board = {
        "schema_version": 1,
        "presence": [
            {
                "key": "antigravity-obs-1@mac-studio-mira:ag-obs-94a1",
                "agent": "antigravity-obs-1",
                "role": "coordinator",
                "tool": "antigravity",
                "user": "mira-chen",
                "host": "mac-studio-mira",
                "session_id": "ag-obs-94a1c3f0",
                "epic": "EPIC_016_OBS",
                "card": "S2-01",
                "owns_paths": ["src/telemetry/otlp_exporter.py", "src/telemetry/span_batcher.py"],
                "worktree": None,
                "branch": "feat/obs-s2-01-otlp",
                "status": "active",
                "is_active": True,
                "age_seconds": 14,
                "note": "Coordinating Stage S2 OTLP span ingestion wave",
                "last_seen": f"{day_iso}T14:51:46Z",
            },
            {
                "key": "claude-code-ui-2@mac-studio-mira:cc-ui-78b2",
                "agent": "claude-code-ui-2",
                "role": "coordinator",
                "tool": "claude-code",
                "user": "devon-okafor",
                "host": "mac-studio-mira",
                "session_id": "cc-ui-78b2e190",
                "epic": "EPIC_016_OBS",
                "card": "S2-02",
                "owns_paths": ["web/topology/graph_stream.ts", "web/topology/edge_layout.ts"],
                "worktree": "../meridian-wt-ui",
                "branch": "feat/obs-s2-02-topology",
                "status": "active",
                "is_active": True,
                "age_seconds": 42,
                "note": "Live multi-agent topology SSE renderer",
                "last_seen": f"{day_iso}T14:51:18Z",
            },
            {
                "key": "codex-sre-1@linux-dev-tomas:cx-sre-41f9",
                "agent": "codex-sre-1",
                "role": "program-lead",
                "tool": "codex",
                "user": "tomas-silva",
                "host": "linux-dev-tomas",
                "session_id": "cx-sre-41f90c22",
                "epic": "EPIC_013_REL",
                "card": "BUG-04",
                "owns_paths": ["src/workers/lease_coordinator.py", "tests/chaos/test_clock_skew_leases.py"],
                "worktree": "../meridian-wt-sre",
                "branch": "fix/rel-bug-04-lease-skew",
                "status": "active",
                "is_active": True,
                "age_seconds": 78,
                "note": "Fixing P0 lease double-dispatch during clock-skew recovery burst",
                "last_seen": f"{day_iso}T14:50:42Z",
            },
            {
                "key": "cursor-agent-3@linux-dev-tomas:cr-obs-55d0",
                "agent": "cursor-agent-3",
                "role": "standalone",
                "tool": "cursor",
                "user": "priya-nair",
                "host": "linux-dev-tomas",
                "session_id": "cr-obs-55d018aa",
                "epic": "EPIC_016_OBS",
                "card": "S2-03",
                "owns_paths": ["src/telemetry/tail_sampler.py"],
                "worktree": "../meridian-wt-sampler",
                "branch": "feat/obs-s2-03-sampler",
                "status": "active",
                "is_active": True,
                "age_seconds": 115,
                "note": "Adaptive tail-sampling window & p99 slow-trace retention",
                "last_seen": f"{day_iso}T14:50:05Z",
            },
        ],
        "reservations": [
            {
                "key": "epic:017",
                "kind": "epic",
                "resource": "EPIC_017",
                "agent": "codex-sre-1",
                "tool": "codex",
                "user": "tomas-silva",
                "host": "linux-dev-tomas",
                "note": "Reserved for Multi-Region Disaster Recovery & Failover Drills",
                "created_at": f"{day_iso}T14:45:00Z",
                "expires_at": f"{day_iso}T15:15:00Z",
                "is_active": True,
                "remaining_seconds": 1440,
            },
            {
                "key": "path:src/telemetry/ring_buffer.py",
                "kind": "path",
                "resource": "src/telemetry/ring_buffer.py",
                "agent": "antigravity-obs-1",
                "tool": "antigravity",
                "user": "mira-chen",
                "host": "mac-studio-mira",
                "epic": "EPIC_016_OBS",
                "note": "Lock-free 64k ring buffer refactor ahead of S4-01 load test",
                "created_at": f"{day_iso}T14:39:40Z",
                "expires_at": f"{day_iso}T15:09:40Z",
                "is_active": True,
                "remaining_seconds": 1120,
            },
        ],
        "messages": [
            {
                "id": f"MSG-{day_iso.replace('-', '')}-141200-a1b2c3",
                "ts": f"{day_iso}T14:12:00Z",
                "from_agent": "antigravity-obs-1",
                "from_tool": "antigravity",
                "from_user": "mira-chen",
                "from_host": "mac-studio-mira",
                "to": "@claude-code-ui-2",
                "epic": "EPIC_016_OBS",
                "card": "S2-01",
                "paths": ["src/telemetry/otlp_exporter.py"],
                "kind": "handoff",
                "reply_to": None,
                "thread_id": f"MSG-{day_iso.replace('-', '')}-141200-a1b2c3",
                "message": "OTLP span stream schema v2.1 is frozen on feat/obs-s2-01-otlp; topology SSE now emits parent_span_id and agent_session_id on every frame.",
            },
            {
                "id": f"MSG-{day_iso.replace('-', '')}-141830-d4e5f6",
                "ts": f"{day_iso}T14:18:30Z",
                "from_agent": "claude-code-ui-2",
                "from_tool": "claude-code",
                "from_user": "devon-okafor",
                "from_host": "mac-studio-mira",
                "to": "@antigravity-obs-1",
                "epic": "EPIC_016_OBS",
                "card": "S2-02",
                "paths": ["web/topology/edge_layout.ts"],
                "kind": "question",
                "reply_to": None,
                "thread_id": f"MSG-{day_iso.replace('-', '')}-141830-d4e5f6",
                "message": "Should collapsed subagent edges aggregate token cost on the server or in web/topology/edge_layout.ts so 10k-span/s streams stay under the 16ms frame budget?",
            },
            {
                "id": f"MSG-{day_iso.replace('-', '')}-142110-789abc",
                "ts": f"{day_iso}T14:21:10Z",
                "from_agent": "antigravity-obs-1",
                "from_tool": "antigravity",
                "from_user": "mira-chen",
                "from_host": "mac-studio-mira",
                "to": "@claude-code-ui-2",
                "epic": "EPIC_016_OBS",
                "card": "S2-01",
                "paths": ["src/telemetry/span_batcher.py"],
                "kind": "answer",
                "reply_to": f"MSG-{day_iso.replace('-', '')}-141830-d4e5f6",
                "thread_id": f"MSG-{day_iso.replace('-', '')}-141830-d4e5f6",
                "message": "Aggregate per-edge rollups in the OTLP span batcher (250ms window) — keeps SSE payloads under 4 KiB/tick and avoids main-thread stalls in the topology canvas.",
            },
            {
                "id": f"MSG-{day_iso.replace('-', '')}-142645-def012",
                "ts": f"{day_iso}T14:26:45Z",
                "from_agent": "codex-sre-1",
                "from_tool": "codex",
                "from_user": "tomas-silva",
                "from_host": "linux-dev-tomas",
                "to": "@cursor-agent-3",
                "epic": "EPIC_013_REL",
                "card": "BUG-04",
                "paths": ["src/workers/lease_coordinator.py"],
                "kind": "debug",
                "reply_to": None,
                "thread_id": f"MSG-{day_iso.replace('-', '')}-142645-def012",
                "message": "Root-caused BUG-04: monotonic lease epoch check skipped wall-clock skew > 400ms after failover. Patch pins fencing token validation to DB logical clock so duplicate dispatches drop to 0.",
            },
            {
                "id": f"MSG-{day_iso.replace('-', '')}-143105-345678",
                "ts": f"{day_iso}T14:31:05Z",
                "from_agent": "codex-sre-1",
                "from_tool": "codex",
                "from_user": "tomas-silva",
                "from_host": "linux-dev-tomas",
                "to": "@all",
                "epic": "EPIC_013_REL",
                "card": "BUG-04",
                "paths": [],
                "kind": "warning",
                "reply_to": None,
                "thread_id": f"MSG-{day_iso.replace('-', '')}-143105-345678",
                "message": "Running 10k-span/s chaos soak against local Postgres on linux-dev-tomas for the next 90s; hold integration tests targeting shared port 5432 until green.",
            },
        ],
        "recently_completed": [
            {
                "key": "antigravity-sec-1@mac-studio-mira:ag-sec-31e8",
                "agent": "antigravity-sec-1",
                "role": "coordinator",
                "tool": "antigravity",
                "user": "mira-chen",
                "host": "mac-studio-mira",
                "epic": "EPIC_015_SEC",
                "last_card": "S2-04",
                "status": "released",
                "is_active": False,
                "age_seconds": 380,
                "note": "Released S2-04 (done): mTLS rotation + RBAC fuzz suite 94/94 green",
                "released_at": f"{day_iso}T14:45:40Z",
                "last_seen": f"{day_iso}T14:45:40Z",
            },
        ],
        "archives": [
            {
                "id": "board-001",
                "epic": "EPIC_015_SEC",
                "file": "archive/EPIC_015_SEC/board-001.jsonl",
                "created_at": f"{day_iso}T14:00:00Z",
                "archived_by": "mira-chen",
                "reason": "Completed EPIC_015_SEC Security Wave 1",
                "count": 28,
                "first_ts": f"{day_iso}T11:10:00Z",
                "last_ts": f"{day_iso}T13:58:22Z",
                "agents": ["antigravity-sec-1", "claude-code-ui-2", "codex-sre-1"],
            },
        ],
    }
    _write_text(DEMO_ROOT / "eos" / "demo_board.json", _json.dumps(demo_board, indent=2) + "\n")

    # ------------------------------------------------------------------
    # 8. Render & Checkpoint every epic + verify 0 stale / 0 errors
    # ------------------------------------------------------------------
    for ep_dir in created_epics:
        ep = epic_mod.load_epic(ep_dir)
        epic_mod.render_epic(ep)
        code, lines = epic_mod.run_checkpoint(ep, now=as_of_dt)
        if code != 0:
            raise RuntimeError(f"Checkpoint failed for {ep.name}:\n" + "\n".join(lines))

    snap = streams_mod.collect_repo_snapshot(
        DEMO_ROOT,
        config_path=cfg_path,
        epic_mod=epic_mod,
        today=as_of,
    )
    stale = streams_mod.scan_repo_stale_evidence(
        DEMO_ROOT,
        config_path=cfg_path,
        epic_mod=epic_mod,
    )
    parse_errors = (snap.get("audit") or {}).get("parse_errors") or []
    if stale:
        raise RuntimeError(f"Unexpected stale evidence in showcase demo: {stale}")
    if parse_errors:
        raise RuntimeError(f"Unexpected parse errors in showcase demo: {parse_errors}")

    return snap["meta"]["counts"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--as-of",
        default=None,
        help="Deterministic reference date YYYY-MM-DD (default: today's local date).",
    )
    args = parser.parse_args(argv)
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    counts = generate_showcase(as_of)
    print(f"Generated Meridian EOS Showcase Demo at {DEMO_ROOT} (as_of={as_of.isoformat()}):")
    for key in (
        "streams",
        "epics",
        "cards",
        "specs",
        "decisions",
        "claimed",
        "ready_now",
        "blocked",
        "done",
        "deferred",
        "open_bugs",
        "total_bugs",
        "awaiting_owner",
        "owner_inbox_pending",
        "overdue_ledger",
        "stale_evidence",
        "knowledge_nodes",
        "knowledge_edges",
        "parse_errors",
    ):
        print(f"  {key:22s}: {counts.get(key, 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
