# Meridian — EOS Showcase Demo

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
