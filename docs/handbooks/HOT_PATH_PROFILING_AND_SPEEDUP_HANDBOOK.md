# EOS Hot-Path Profiling & Language-Agnostic Speedup Handbook

This handbook explains how to run disciplined, profile-guided performance optimization loops in **EOS (Epic Operating System)** across Python, Rust, Go, JavaScript/TypeScript, Java/JVM, and C/C++ without premature native rewrites or benchmark theater.

## Table of Contents

1. [Overview & Three-Tier Speedup Ladder](#1-overview--three-tier-speedup-ladder)
2. [Zero-Dep Profiler Hints (`eos init --xray`)](#2-zero-dep-profiler-hints-eos-init---xray)
3. [Pure-YAML Templates & `profile-guided-speedup` Blueprint](#3-pure-yaml-templates--profile-guided-speedup-blueprint)
4. [Quantitative Tier 2 Criteria (When Rust / JIT Is Justified)](#4-quantitative-tier-2-criteria-when-rust--jit-is-justified)
5. [Worked `cProfile` & Tier 0/1 Speedup Example](#5-worked-cprofile--tier-01-speedup-example)
6. [Longitudinal Ratchet, Troubleshooting & Parity Verification](#6-longitudinal-ratchet-troubleshooting--parity-verification)
7. [Related Documentation](#7-related-documentation)

---

## 1. Overview & Three-Tier Speedup Ladder

Most performance regressions and optimization rewrites fail because engineers optimize unmeasured guesses or introduce complex native toolchains before fixing algorithmic bottlenecks. EOS enforces a strict **Measure-First Three-Tier Ladder**:

| Tier | Approach | When Allowed |
| :--- | :--- | :--- |
| **Tier 0** | Algorithmic & I/O fixes (batching, caching, removing quadratic scans, eliminating subprocesses in hot loops) | Always first — zero new build/runtime dependencies |
| **Tier 1** | Runtime & stdlib/vectorized tuning (precompiled regexes, `os.stat` caching, SQLite indexes, memoryviews, worker pooling) | After Tier 0 baseline profiling confirms CPU or I/O hotspots |
| **Tier 2** | Native Rust/Cython/JIT/WASM extension | Strictly gated behind `perf-rust-jit-eval` (`ast_purity == pure_cpu`, `self_cpu >= 10%` after Tier 0/1, explicit Project Owner approval) |

[↑ Back to Top](#table-of-contents)

---

## 2. Zero-Dep Profiler Hints (`eos init --xray`)

`eos init --xray` automatically detects project manifests (`pyproject.toml`, `Cargo.toml`, `go.mod`, `package.json`, `pom.xml`/`build.gradle`, `CMakeLists.txt`/`meson.build`, `Makefile`) and outputs zero-dependency profiler commands in `profiler_hints` (using only standard language profilers, zero extra packages required by EOS):

| Stack | Detected Tools | Standard Command |
| :--- | :--- | :--- |
| **Python** | `cProfile`, `py-spy` | `python3 -m cProfile -s tottime <script.py>` |
| **Rust** | `cargo-flamegraph`, `criterion` | `cargo flamegraph --bin <target>` / `cargo bench` |
| **Go** | `go test -cpuprofile`, `pprof` | `go test -cpuprofile=cpu.prof -bench=.` |
| **JavaScript / TypeScript** | `--cpu-prof` | `node --cpu-prof <entry.js>` |
| **Java / JVM** | `async-profiler`, `JFR` | `asprof -d 30 -f profile.html <pid>` |
| **C / C++** | `perf`, `Instruments` | `perf record -F 99 -g -- ./<bin> && perf report` |

Preview detected stacks and profiler hints without touching your repository:

```sh
python3 eos/epic.py init --dry-run --json
```

[↑ Back to Top](#table-of-contents)

---

## 3. Pure-YAML Templates & `profile-guided-speedup` Blueprint

Instantiate the complete profile-guided optimization loop atomically under `epic_lock`:

```sh
# 1. Preview the profile-guided speedup card graph
python3 eos/epic.py blueprint apply profile-guided-speedup --epic specs/EPIC_001_PERF --var target="Parser Hot Path" --var budget_ms="25" --var include_native_eval="false" --dry-run

# 2. Apply the blueprint (adds perf-hotpath-audit, implementation, and optional perf-rust-jit-eval)
python3 eos/epic.py blueprint apply profile-guided-speedup --epic specs/EPIC_001_PERF --var target="Parser Hot Path" --var budget_ms="25" --var include_native_eval="false"
```

- **`perf-hotpath-audit` (`S1`):** Pins a baseline profile + p50/p95/p99 latency snapshot (`epic.py snapshot`), sets the target `--budget_ms`, and executes Tier 0/1 improvements first.
- **`perf-rust-jit-eval` (`S2`, conditional `when: "include_native_eval=true"`):** Evaluates Tier 2 native acceleration strictly against quantitative criteria before writing any Rust/C/JIT code.

[↑ Back to Top](#table-of-contents)

---

## 4. Quantitative Tier 2 Criteria (When Rust / JIT Is Justified)

Never introduce a Rust/C/JIT dependency for I/O-bound code, CLI startup scripts, or unmeasured loops. `perf-rust-jit-eval` requires **all** of the following gates to pass:

1. **Tier 0 & Tier 1 exhausted:** Algorithmic and stdlib/caching optimizations are already merged and benchmarked.
2. **`ast_purity == pure_cpu`:** The hotspot is CPU-bound pure computation (parsing, hashing, graph traversal, numerical kernels), not network, subprocess, or disk-blocking I/O.
3. **`self_cpu >= 10%`:** Post-Tier-1 flamegraph/profile measurements confirm the target function accounts for at least `10%` of end-to-end wall-clock runtime.
4. **Correctness parity oracle:** Differential equivalence tests compare the pure baseline implementation against the native candidate across edge cases and seeded fuzz inputs.
5. **Explicit Project Owner approval & fallback:** Surface build/packaging/wheel tradeoffs under `## Decisions for you` before adding native build dependencies, and keep a pure-language fallback where portability matters.

[↑ Back to Top](#table-of-contents)

---

## 5. Worked `cProfile` & Tier 0/1 Speedup Example

A real profiling session always starts by capturing call counts and cumulative time on a realistic benchmark fixture (never guessing from microbenchmarks). Below is a compact Python `cProfile` harness and the exact pattern that eliminates repeated config/YAML I/O inside loops:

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

### Common Tier 0/1 Bottleneck Patterns & Fixes

| Symptom in `cProfile` | Root Cause | Tier 0/1 Fix |
| :--- | :--- | :--- |
| `yaml.load` / `load_repo_config` called `1,000+` times | Re-parsing YAML configs or `EPIC.md` inside an inner per-card loop | Hoist config/policy reads outside the loop; memoize by `(path, mtime_ns, size, ino)` within a single snapshot pass |
| `subprocess.run(["git", ...])` dominates `select.poll` | Per-item `git rev-parse` or `git check-ignore` invocations | Batch via `git check-ignore --stdin -z` or resolve `.git` `gitdir:` pointers directly in Python |
| `Path.resolve()` / `posix.lstat` > 20% of CPU | Re-resolving already-canonical paths inside tight loops | Resolve `repo_root` and base storage roots once per pass and reuse string-prefix relative checks |
| Cold CLI startup > 40 ms | Building 200+ `argparse` subparsers and `gettext.find()` before dispatch | Lazy-construct only the target subparser unless `--help` or an unknown command is passed |

[↑ Back to Top](#table-of-contents)

---

## 6. Longitudinal Ratchet, Troubleshooting & Parity Verification

Prevent performance regressions from creeping back in after optimization:

1. **Pin baseline & post-fix benchmark snapshots** (`epic.py snapshot`) and record real benchmark verification receipts via `epic.py verify <ID> --epic <EPIC_DIR> -- <benchmark_cmd>`.
2. **Track longitudinal trends:** Append structured `{commit_sha, target, p50_ms, p95_ms, p99_ms, rss_mb}` entries to a repo benchmark ledger (e.g., `perf_history.jsonl`) or pair with `eos-eval-regression-gate.yml` in CI.
3. **Verify zero semantic drift:** Run full correctness + differential parity assertions (comparing optimized output against uncached baseline output on edge cases) before marking `perf-hotpath-audit` or `perf-rust-jit-eval` `done`.

```sh
# Verify parity and latency ratchet tests, then record a card verification receipt
python3 -m pytest -q tests/test_v191_perf_and_blueprints.py
python3 eos/epic.py verify S2-04 --epic specs/EPIC_001_PERF -- python3 -m pytest -q tests/test_v191_perf_and_blueprints.py
```

### Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| Warm run fast, cold run slow | In-memory cache hides per-call YAML/subprocess storms on cold start | Always benchmark with `clear_caches()` between iterations (`cold p50`) |
| Optimization breaks live-edit detection | Memo cache lacks `mtime_ns` / `size` or cross-call invalidation | Scope cache to one pass or validate `_stat_sig(path)` on every hit |
| `perf-rust-jit-eval` rejected at review | Hotspot is I/O-bound (`ast_purity != pure_cpu`) or `< 10%` `self_cpu` | Keep optimization in Tier 0/1 stdlib/algorithmic improvements |

[↑ Back to Top](#table-of-contents)

---

## 7. Related Documentation

- **[Templates, Blueprints & UI Highlight Decks Handbook](TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md)** — Full list of all `23` templates, `14` loop blueprints, and `9` mandate presets.
- **[Experiments & AutoResearch Handbook](EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md)** — Mechanical-oracle beam/greedy optimization loops (`--with-module experiments`).
- **[EOS Best Practices Handbook](EOS_BEST_PRACTICES_HANDBOOK.md)** · **[Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)**

[↑ Back to Top](#table-of-contents)
