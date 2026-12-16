# 050_000_UWD — Opt-In 3-Layer Upstream Ecosystem Drift Radar

**Theme:** Give any repository (and SwarmCNS maintainers themselves) a `$0`, strictly opt-in radar for moving-target external CLIs, protocols, REST APIs, and zero-dependency SDK connectors — complementing Dependabot/Renovate without ever patching SwarmCNS core inside consuming user repos.

## Standing Design Decisions & Non-Negotiable Boundaries

1. **Strictly Opt-In (`upstream_watch.enabled: false` by default):**
   - SwarmCNS makes **zero** outbound network requests and **zero** background polls unless a repo owner explicitly opts in (`cns upstream init` / `upstream_watch.enabled: true`).
2. **Consuming-Repo Core-Protection Boundary (Hard Mechanical Guard):**
   - In a consuming developer's repo, `cns/upstream_watch.yaml` watches **that repo's own external dependencies, APIs, CLIs, and adapters** (e.g., Stripe, Plaid, Cloudflare, OpenAI/Gemini APIs, internal vendor CLIs, OpenAPI specs) — **NEVER** SwarmCNS's own installed `cns/` or `eos/` runtime files.
   - SwarmCNS core connectors are maintained upstream by SwarmCNS maintainers (who dogfood `EPIC_050_UWD` inside `swarmcns/swarmcns`) and delivered cleanly to users via `pip install -U swarmcns` + `scripts/install.py --upgrade` (`cns upgrade-check`).
   - `install.py` and `cns init` **MUST NEVER** copy SwarmCNS's own `cns/upstream_watch.yaml` into consuming repos, and `cns_upstream.py` mechanically rejects `owned_adapters` targeting `cns/` or `eos/` inside consuming repos.
3. **Zero Patch Noise (Complements Dependabot / Renovate):**
   - Dependabot and Renovate already own manifest-pinned package version bumps (`requirements.txt`, `package.json`).
   - `cns upstream` targets the gap Dependabot misses: non-manifest CLIs, IDE harnesses, MCP/ACP specs, REST APIs, and zero-dependency SDK adapters — filtering out patch bumps by default (`major_minor` + breaking/deprecated/removed/renamed keyword detection) and deduplicating auto-filed cards by `(upstream_id, target_version)`.

## Architecture (3 Layers)

- **Layer 1 — Declarative Watch Manifest (`cns/upstream_watch.yaml`) + `framework/cns_upstream.py`:** Pure stdlib + PyYAML, public zero-auth feeds (GitHub Releases Atom, PyPI JSON API, npm registry, protocol changelogs), HTTPS/SSRF validation, `last_audited_version`, `owned_adapters`, and Lean 4 `#78` (`UpstreamDriftGateMatrix.lean`).
- **Layer 2 — CLI, Read-Only MCP & Deduplicated Auto-Carding (`cns upstream init|check|ack|status`, `cns_upstream_status` keeping `core=20`):** Dry-run by default; `--card` opens/deduplicates a scoped SwarmCNS card with `--owns-paths <owned_adapters>` and `P1`/`P2` severity; optional `$0` Wake-on-Alert local sidecar template.
- **Layer 3 — Weekly Isolated Live-SDK Canary CI (`examples/ci/upstream-canary.yml` + SwarmCNS dogfood `.github/workflows/upstream-canary.yml`):** Isolated Monday cron running real `pip install` import/signature smoke tests against `examples/integrations/` (LangGraph, CrewAI, Google ADK, OpenAI Agents SDK) without touching zero-dep core CI.

*(Live task status, owners, and dependency graphs live exclusively in `_cns/work/`, `_cns/STATE.md`, and `_cns/generated/DAG.md`.)*
