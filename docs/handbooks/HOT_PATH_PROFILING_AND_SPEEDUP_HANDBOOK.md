# SwarmCNS™ Hot-Path Profiling & Language-Agnostic Speedup Handbook

This handbook explains how to run disciplined, profile-guided performance optimization loops in **SwarmCNS** across Python, Rust, Go, JavaScript/TypeScript, Java/JVM, and C/C++ without premature native rewrites or benchmark theater. It is written for performance-minded developers, Metaswarm coordinators, and repository maintainers eliminating real bottlenecks safely.

## Table of Contents

1. [1. Executive Summary](#1-executive-summary)
2. [2. Real-World Use Cases](#2-real-world-use-cases)
3. [3. Concrete High-Level Worked Example](#3-concrete-high-level-worked-example)
4. [4. Step-by-Step Setup & Implementation Guide](#4-step-by-step-setup--implementation-guide)
5. [5. Full Technical Specification & Reference Details](#5-full-technical-specification--reference-details)
6. [Related Documentation](#related-documentation)

---

## 1. Executive Summary

### What It Is

The **Profile-Guided Speedup Loop** is SwarmCNS's repeatable, language-agnostic workflow for measuring real bottlenecks, fixing algorithmic and I/O waste first, proving behavioral parity, and locking latency gains with automated benchmark ratchets. Instead of guessing which function is slow or jumping straight into complex native extensions, SwarmCNS pairs stack-aware profiler hints (`cns init --xray`) with a structured multi-card blueprint (`profile-guided-speedup`).

### What Problem It Solves

Most optimization efforts fail for two reasons: engineers tune microbenchmarks that never mattered in production, or they introduce Rust, Cython, or JIT build toolchains to speed up code that is actually stalled on repeated YAML parsing, subprocess spawns, or unindexed disk scans. Even worse, ad-hoc speedups frequently break live-edit cache invalidation or regress silently a few weeks later. SwarmCNS enforces measurement, differential parity checks, and explicit human approval before adding native dependencies.

### Who It Is For

- **Solo engineers and Metaswarm coordinators** diagnosing slow CLI startups, parsers, snapshot collectors, or API handlers.
- **Tech leads and maintainers** preventing premature native rewrites and enforcing quantitative latency budgets.
- **Multi-language teams** wanting standardized profiling commands across Python, Rust, Go, TypeScript, JVM, and C/C++ without installing extra profiling dependencies.

### Key Mental Model: The Three-Tier Speedup Ladder

SwarmCNS enforces a strict **Measure-First Three-Tier Ladder** where lower tiers must be measured and exhausted before higher tiers are allowed:

| Tier | Approach | When Allowed |
| :--- | :--- | :--- |
| **Tier 0** | Algorithmic & I/O fixes (batching, caching, removing quadratic scans, eliminating subprocesses in hot loops) | Always first — zero new build/runtime dependencies |
| **Tier 1** | Runtime & stdlib/vectorized tuning (precompiled regexes, `os.stat` caching, SQLite indexes, memoryviews, worker pooling) | After Tier 0 baseline profiling confirms CPU or I/O hotspots |
| **Tier 2** | Native Rust/Cython/JIT/WASM extension | Strictly gated behind `perf-rust-jit-eval` (`ast_purity == pure_cpu`, `self_cpu >= 10%` after Tier 0/1, explicit Project Owner approval) |

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Team / Role | Trigger | Practical Outcome with `profile-guided-speedup` |
| :--- | :--- | :--- |
| **CLI / Tooling Maintainer** | Cold CLI startup or repository snapshot exceeds 250 ms on 50+ epics | Baseline `cProfile` pinpoints repeated `yaml.load` and `git check-ignore` subprocess storms; Tier 0/1 memoization cuts latency without native code |
| **Backend Services Team** | API request p95 latency creeps upward after new parser rules land | `perf-hotpath-audit` pins baseline p50/p95/p99 snapshots and pairs `perf_history.jsonl` with CI regression gates |
| **Compute Kernel Engineer** | Pure-CPU graph traversal or hash kernel still consumes >10% `self_cpu` after Tier 0/1 tuning | Conditional `perf-rust-jit-eval` validates `ast_purity == pure_cpu`, runs a differential parity oracle, and surfaces build/wheel tradeoffs under `## Decisions for you` |
| **Polyglot Platform Lead** | Onboarding agents onto unfamiliar Rust, Go, JVM, or Node services | `cns init --dry-run --json` auto-detects project manifests and emits zero-dep profiler commands (`pprof`, `cargo-flamegraph`, `--cpu-prof`, `perf`) |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

Suppose a repository snapshot command starts taking 1.8 seconds on a 50-epic workspace, and an engineer asks a Metaswarm to bring cold p50 under `25` ms without adding native build chains unless strictly warranted:

1. **Detect stack hints & instantiate the loop:** The coordinator previews profiler hints with `epic.py init --dry-run --json` and applies `profile-guided-speedup` (`--var target="Snapshot Collector" --var budget_ms="25" --var include_native_eval="false"`), atomically creating `S1-01` (`perf-hotpath-audit`), `S1-02` (Tier 1 implementation), `S2-01` (`security-audit-sweep`), `S3-01` (benchmark ratchet), and `S3-02` (`human-gate`)—while cleanly pruning `perf-rust-jit-eval` because `include_native_eval` is `false`.
2. **Capture cold baseline & expose the real bottleneck:** An agent claims `S1-01`, runs `cProfile` after `clear_caches()`, and posts to the board that `load_repo_config()` and `module_hooks_by_name()` are firing over 2,000 times per pass, while per-file `git check-ignore` calls dominate wall-clock time.
3. **Apply Tier 0/1 fixes & verify parity:** On `S1-02`, the engineer hoists config reads outside the per-card loop, batches ignore checks via `git check-ignore --stdin -z`, and keys pass-level memoization on `(path, mtime_ns, size, ino)` so live edits invalidate immediately. Differential tests verify byte-for-byte snapshot parity against the uncached path across single-repo and concurrent multi-thread runs.
4. **Lock the ratchet & collect human sign-off:** On `S3-01`, the agent pins the baseline and post-fix snapshots (`epic.py snapshot`), records a real `epic.py verify` receipt running `tests/test_v191_perf_and_blueprints.py`, appends `{commit_sha, target, p50_ms, p95_ms, p99_ms, rss_mb}` to `perf_history.jsonl`, and hands off to `S3-02` in the Dashboard Kanban view for final Project Owner approval.

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

Follow these steps to profile a hot path, apply Tier 0/1 speedups, and enforce longitudinal regression gates.

### Step 1: Inspect Detected Stack & Zero-Dep Profiler Hints

Preview the repository's detected language manifests and standard profiler commands without modifying any files:

```sh
# Preview detected stacks and profiler_hints without touching your repository
python3 cns/epic.py init --dry-run --json
```

### Step 2: Instantiate the `profile-guided-speedup` Blueprint

Preview and apply the complete profile-guided optimization loop atomically under `epic_lock`:

```sh
# 1. Preview the profile-guided speedup card graph
python3 cns/epic.py blueprint apply profile-guided-speedup --epic specs/EPIC_001_PERF --var target="Parser Hot Path" --var budget_ms="25" --var include_native_eval="false" --dry-run

# 2. Apply the blueprint (adds perf-hotpath-audit, implementation, and optional perf-rust-jit-eval)
python3 cns/epic.py blueprint apply profile-guided-speedup --epic specs/EPIC_001_PERF --var target="Parser Hot Path" --var budget_ms="25" --var include_native_eval="false"
```

### Step 3: Profile Cold & Warm Runs Before Editing

Capture call counts, cumulative time, and cold median latency on a realistic fixture before touching implementation code:

```sh
# 1. Profile a hot snapshot or parser call and inspect top cumulative bottlenecks
python3 -c '
import cProfile, pstats, sys
sys.path.insert(0, "framework")
import streams
pr = cProfile.Profile()
pr.enable()
streams.collect_repo_snapshot(".", lite=True)
pr.disable()
pstats.Stats(pr).sort_stats("cumtime").print_stats(15)
'

# 2. Record p50/p95 wall-clock timing across cold and warm passes
python3 -c '
import statistics, sys, time
sys.path.insert(0, "framework")
import streams
times = []
for _ in range(5):
    streams.clear_caches()
    t0 = time.perf_counter()
    streams.collect_repo_snapshot(".", lite=True)
    times.append((time.perf_counter() - t0) * 1000)
print(f"cold p50={statistics.median(times):.2f}ms")
'
```

### Step 4: Verify Parity, Lock the Ratchet, and Record a Receipt

Prove behavioral equivalence against the uncached baseline and attach a verifiable benchmark receipt to the card:

```sh
# Verify parity and latency ratchet tests, then record a card verification receipt
python3 -m pytest -q tests/test_v191_perf_and_blueprints.py
python3 cns/epic.py verify S2-04 --epic specs/EPIC_001_PERF -- python3 -m pytest -q tests/test_v191_perf_and_blueprints.py
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Zero-Dep Profiler Hints (`cns init --xray`)

`cns init --xray` automatically detects project manifests (`pyproject.toml`, `Cargo.toml`, `go.mod`, `package.json`, `pom.xml`/`build.gradle`, `CMakeLists.txt`/`meson.build`, `Makefile`) and outputs zero-dependency profiler commands in `profiler_hints` (using only standard language profilers, zero extra packages required by SwarmCNS):

| Stack | Detected Tools | Standard Command |
| :--- | :--- | :--- |
| **Python** | `cProfile`, `py-spy` | `python3 -m cProfile -s tottime <script.py>` |
| **Rust** | `cargo-flamegraph`, `criterion` | `cargo flamegraph --bin <target>` / `cargo bench` |
| **Go** | `go test -cpuprofile`, `pprof` | `go test -cpuprofile=cpu.prof -bench=.` |
| **JavaScript / TypeScript** | `--cpu-prof` | `node --cpu-prof <entry.js>` |
| **Java / JVM** | `async-profiler`, `JFR` | `asprof -d 30 -f profile.html <pid>` |
| **C / C++** | `perf`, `Instruments` | `perf record -F 99 -g -- ./<bin> && perf report` |

### Blueprint Cards & Conditional Native Evaluation

- **`perf-hotpath-audit` (`S1`):** Pins a baseline profile + p50/p95/p99 latency snapshot (`epic.py snapshot`), sets the target `--budget_ms`, and executes Tier 0/1 improvements first.
- **`perf-rust-jit-eval` (`S2`, conditional `when: "include_native_eval=true"`):** Evaluates Tier 2 native acceleration strictly against quantitative criteria before writing any Rust/C/JIT code.

### Quantitative Tier 2 Criteria (When Rust / JIT Is Justified)

Never introduce a Rust/C/JIT dependency for I/O-bound code, CLI startup scripts, or unmeasured loops. `perf-rust-jit-eval` requires **all** of the following gates to pass:

1. **Tier 0 & Tier 1 exhausted:** Algorithmic and stdlib/caching optimizations are already merged and benchmarked.
2. **`ast_purity == pure_cpu`:** The hotspot is CPU-bound pure computation (parsing, hashing, graph traversal, numerical kernels), not network, subprocess, or disk-blocking I/O.
3. **`self_cpu >= 10%`:** Post-Tier-1 flamegraph/profile measurements confirm the target function accounts for at least `10%` of end-to-end wall-clock runtime.
4. **Correctness parity oracle:** Differential equivalence tests compare the pure baseline implementation against the native candidate across edge cases and seeded fuzz inputs.
5. **Explicit Project Owner approval & fallback:** Surface build/packaging/wheel tradeoffs under `## Decisions for you` before adding native build dependencies, and keep a pure-language fallback where portability matters.

### Common Tier 0/1 Bottleneck Patterns & Fixes

| Symptom in `cProfile` | Root Cause | Tier 0/1 Fix |
| :--- | :--- | :--- |
| `yaml.load` / `load_repo_config` called `1,000+` times | Re-parsing YAML configs or `EPIC.md` inside an inner per-card loop | Hoist config/policy reads outside the loop; memoize by `(path, mtime_ns, size, ino)` within a single snapshot pass |
| `subprocess.run(["git", ...])` dominates `select.poll` | Per-item `git rev-parse` or `git check-ignore` invocations | Batch via `git check-ignore --stdin -z` or resolve `.git` `gitdir:` pointers directly in Python |
| `Path.resolve()` / `posix.lstat` > 20% of CPU | Re-resolving already-canonical paths inside tight loops | Resolve `repo_root` and base storage roots once per pass and reuse string-prefix relative checks |
| Cold CLI startup > 40 ms | Building 200+ `argparse` subparsers and `gettext.find()` before dispatch | Lazy-construct only the target subparser unless `--help` or an unknown command is passed |

### Longitudinal Ratchet & Parity Verification

Prevent performance regressions from creeping back in after optimization:

1. **Pin baseline & post-fix benchmark snapshots** (`epic.py snapshot`) and record real benchmark verification receipts via `epic.py verify <ID> --epic <EPIC_DIR> -- <benchmark_cmd>`.
2. **Track longitudinal trends:** Append structured `{commit_sha, target, p50_ms, p95_ms, p99_ms, rss_mb}` entries to a repo benchmark ledger (e.g., `perf_history.jsonl`) or pair with `cns-eval-regression-gate.yml` in CI.
3. **Verify zero semantic drift:** Run full correctness + differential parity assertions (comparing optimized output against uncached baseline output on edge cases) before marking `perf-hotpath-audit` or `perf-rust-jit-eval` `done`.

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| Warm run fast, cold run slow | In-memory cache hides per-call YAML/subprocess storms on cold start | Always benchmark with `clear_caches()` between iterations (`cold p50`) |
| Optimization breaks live-edit detection | Memo cache lacks `mtime_ns` / `size` or cross-call invalidation | Scope cache to one pass or validate `_stat_sig(path)` on every hit |
| `perf-rust-jit-eval` rejected at review | Hotspot is I/O-bound (`ast_purity != pure_cpu`) or `< 10%` `self_cpu` | Keep optimization in Tier 0/1 stdlib/algorithmic improvements |

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- **[Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Full list of all `28` templates, `24` loop blueprints (`19` engineering + `5` vertical), `13` optional specialist personas, and `9` mandate presets.
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — Mechanical-oracle beam/greedy optimization loops (`--with-module experiments`).
- **[SwarmCNS Best Practices Handbook](CNS_BEST_PRACTICES_HANDBOOK.md)** · **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)**

[↑ Back to Top](#table-of-contents)
