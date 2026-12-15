# SwarmCNS Chain Examples

Sanitized, zero-cost (`print_only`) starter manifests for `cns chain`.

## Included Manifests

| File | Pattern | Concurrency |
| :--- | :--- | :--- |
| `two-wave-demo.json` | Sequential 2-wave chain with `base_from_upstream: true` and sentinel handoff | `max_concurrent: 2` |
| `parallel-three-stream-demo.json` | 3 parallel isolated worktree streams fanning into 1 integration stream | `max_concurrent: 3` |

## Quick Preview & Dry-Run

Preview a manifest and compute its canonical SHA-256 without writing runtime state:

```sh
cns chain plan --file examples/chains/two-wave-demo.json
```

Save the draft to `.cns-board/chains/`, approve the exact SHA-256 prefix, and start watching:

```sh
cns chain plan --file examples/chains/parallel-three-stream-demo.json --save
```

```sh
cns chain approve parallel-three-stream-demo --confirm-sha <sha256_prefix>
```

```sh
cns chain start parallel-three-stream-demo --watch
```

All example manifests default to `"adapter": "print_only"` so you can test worktree isolation, DAG ordering, and exit receipts locally at zero API cost before switching streams to `"claude"`, `"codex"`, `"gemini"`, `"cursor-agent"`, or `"opencode"`.
