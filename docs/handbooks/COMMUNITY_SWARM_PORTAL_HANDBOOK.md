# Community Swarms & Public Portal API Handbook

Publish a zero-PII public progress portal for open-source engineering campaigns or distributed Lean 4 theorem-proving Metaswarms, and onboard external contributors using SSH proof-of-possession—without ever exposing your local SwarmCNS™ Dashboard to the public internet. This handbook serves community maintainers, open-source Team Leaders, and external contributors.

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

SwarmCNS's **Community Swarm Portal** lets open-source teams publish live, interactive project progress maps (`public-status.json`, `embed.html`, and the zero-CDN `<cns-progress-map>` web component) to any static host, while onboarding outside contributors through structured GitHub Issues backed by cryptographic SSH proof-of-possession.

### What Problem It Solves

Opening a multi-agent engineering or Lean 4 formalization campaign to outside contributors creates two competing pressures:

1. **Visibility without exposing internals:** Visitors and sponsors want to watch live progress across epics, `sorry` burn-downs, or experiment leaderboards, yet exposing your local Dashboard (`epic.py site serve`) or dumping raw repository snapshots risks leaking private CRM/ops streams, local file paths, emails, or API keys.
2. **Open onboarding without handle spoofing or DoS:** Accepting contributor applications over public web forms or unauthenticated HTTP servers invites spam, handle impersonation, and prompt injection.

SwarmCNS solves both with a **zero-server static portal** and **SSH-authenticated GitHub Issue intake**: public exports build strictly from an allowlist and abort before writing if any secret or PII is detected, while prospective contributors prove ownership of their SSH key before entering a bounded, fenced review queue.

### Who It Is For

- **Open-source maintainers and Team Leaders** publishing live roadmap or theorem-proving dashboards on GitHub Pages, Cloudflare Pages, or documentation sites.
- **Distributed research campaigns** coordinating external contributors across Lean 4 proof Metaswarms or AutoResearch leaderboards.
- **External contributors** applying to join a public Metaswarm cleanly—and leaving cleanly when their work rotates off.

### Key Mental Model & Non-Destructive Defaults

- **Loopback stays loopback:** `cns/epic.py site serve` remains bound strictly to `127.0.0.1` and never opens an unauthenticated public HTTP intake server.
- **Allowlist-only public exports:** `export_public_progress()` never dumps raw internal snapshots; it constructs `public-status.json` strictly from an explicit allowlist and fails closed (`PublicExportHygieneError`) on any secret, email, or private path.
- **Human-gated membership lifecycle:** Accepting applications, declining applications, and voluntarily leaving a team are strictly human-only escapes (`COMMUNITY_HUMAN_ONLY_ESCAPES`)—never callable by MCP agents.

[↑ Back to Top](#table-of-contents)

---

## 2. Real-World Use Cases

| Role / Scenario | Trigger | How the Community Portal Helps | Practical Outcome |
| :--- | :--- | :--- | :--- |
| **OSS Maintainer Publishing Live Roadmap** | Every push to `main` or 30-minute GitHub Actions cron | Runs `site export-public --out ./public-site --with-embed` and deploys to GitHub Pages | Visitors browse live Subway, Grid, and Gantt views with zero backend servers to patch |
| **Lean 4 Proof Campaign Organizer** | Dozens of theorems and `sorry` obligations span parallel epics | Exports `lean_sorry_burndown` and `progress_map` into `public-status.json` | Contributors see exact remaining subgoals and click **Apply to Join Swarm** |
| **Docs Site Embedding Interactive Status** | Wants live swarm progress inside Next.js or static docs without an iframe | Mounts `<cns-progress-map>` via Shadow-DOM `cns-widget.js` | Zero external CDN dependencies, zero `innerHTML`, and zero CSS collisions with host styles |
| **Team Leader Onboarding External Contributors** | Receives an `[Apply]` GitHub Issue from `@carol` | Verifies SSH signature in namespace `eos-apply` (`team apply`) and mints a fingerprint-bound 10-minute invite | Stolen invite tokens are rejected at `team join`; bounded queue stops spam floods |
| **Contributor Rotating Off Campaign** | Finishes assigned epic and steps away | Runs `cns team leave --reason "Rotating off campaign"` | Active claims release back to `todo`, key leaves `allowed_signers`, and local identity revokes cleanly |

[↑ Back to Top](#table-of-contents)

---

## 3. Concrete High-Level Worked Example

### Story: Publishing a GitHub Pages Progress Map and Onboarding Contributor `@carol`

1. **Maintainer exports and embeds the portal:** From the local Dashboard Overview Progress Map header, the Team Leader clicks **`Embed`** (`#embedCodeDialog`)—or runs `epic.py site export-public --out ./public-site --with-embed --json` in `.github/workflows/eos-public-portal.yml`. SwarmCNS validates the allowlisted payload against `check_public_secret_hygiene()`, writes `public-status.json`, `cns-widget.js`, and `embed.html` atomically, and deploys to GitHub Pages.
2. **Prospective contributor clicks Apply:** Carol visits the embedded `<cns-progress-map>` widget, clicks **Apply to Join Swarm** (validated strictly as `https://`), and opens the structured GitHub Issue form with her `@carol` handle, SSH public key, hardware specs, and statement of purpose.
3. **SSH proof-of-possession & fenced intake:** The Team Leader issues a single-use challenge (`CHG-20261206-150000-abcd1234`) via `cns team apply --request-challenge --github @carol --json`. Carol signs it in namespace `eos-apply` using `ssh-keygen -Y sign`, and the Leader imports the issue with `cns team apply --issue-file ./issue-42.json --json`. SwarmCNS verifies the signature and stores a `<untrusted_application>`-fenced record in `.cns-board/applications.json`.
4. **Fingerprint-bound invite & join:** The Leader inspects `cns team applications --status pending`, runs `cns team accept-application APP-... --role contributor --by alice`, and sends the 10-minute invite. When Carol runs `~/.cns/bin/cns team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo`, `cns_board.redeem_invite()` confirms her presented key matches the invite's bound `ssh_key_fingerprint`.

```text
[site export-public] hygiene=PASS (0 PII/secrets) -> public-status.json + cns-widget.js + embed.html
[team apply] @carol SSH PoP verified (ns=eos-apply) -> APP-20261206-150000-a1b2c3 (fenced)
[team accept-application] alice -> 10m invite bound to ssh_key_fingerprint SHA256:...
```

[↑ Back to Top](#table-of-contents)

---

## 4. Step-by-Step Setup & Implementation Guide

### Step 1: Export the Public Status JSON and Widget Bundle

Generate `public-status.json` alone or alongside the zero-CDN embeddable widget bundle (`cns-widget.js` and `embed.html`):

```sh
# Export only public-status.json
python3 cns/epic.py site export-public --out ./public-site

# Export public-status.json + cns-widget.js + embed.html
python3 cns/epic.py site export-public --out ./public-site --with-embed

# Emit machine-readable export summary
python3 cns/epic.py site export-public --out ./public-site --with-embed --json
```

You can also click **`Embed`** (`#embedCodeDialog`) directly from the local Dashboard Overview Progress Map header to copy ready-to-paste `<iframe>`, `<cns-progress-map>`, or GitHub Actions workflow snippets with `https://`-only Apply URL validation.

### Step 2: Embed via Iframe or Shadow-DOM Web Component

Host `./public-site/` on GitHub Pages, Cloudflare Pages, Netlify, or any static bucket. Choose either a sandboxed `<iframe>` or the Shadow-DOM `<cns-progress-map>` web component:

```html
<!-- Option A: Sandboxed iframe -->
<iframe
  src="https://your-org.github.io/your-swarm/embed.html?mode=subway&color=status&theme=auto&apply=https%3A%2F%2Fgithub.com%2Fyour-org%2Fyour-swarm%2Fissues%2Fnew%3Ftemplate%3Dcontributor-application.yml"
  title="SwarmCNS Community Swarm Progress"
  width="100%"
  height="540"
  loading="lazy"
  sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"
  style="border: 0; border-radius: 12px;"
></iframe>
```

```html
<!-- Option B: Shadow-DOM Web Component -->
<script src="https://your-org.github.io/your-swarm/cns-widget.js" defer></script>

<cns-progress-map
  src="https://your-org.github.io/your-swarm/public-status.json"
  mode="subway"
  color="status"
  theme="auto"
  apply-url="https://github.com/your-org/your-swarm/issues/new?template=contributor-application.yml"
></cns-progress-map>
```

### Step 3: Enable Community Applications & Onboard With SSH PoP

Opt in inside `cns/cns_repo_config.yaml`:

```yaml
community:
  applications_enabled: true
  require_ssh_pop: true
  default_role: contributor
```

Then run the 3-step SSH proof-of-possession challenge flow:

```sh
# 1. Leader generates a single-use challenge nonce (CHG-...) for the applicant
python3 cns/epic.py team apply --request-challenge --github @carol --json

# 2. Applicant signs the challenge string with their SSH private key in namespace eos-apply
printf '%s' 'eos-apply:my-swarm:carol:<nonce>' | ssh-keygen -Y sign -f ~/.ssh/id_ed25519 -n eos-apply > challenge.sig

# 3a. Leader imports an exported GitHub Issue JSON or Markdown file
python3 cns/epic.py team apply --issue-file ./issue-42.json --json

# 3b. Or submit directly via CLI flags
python3 cns/epic.py team apply \
  --github carol \
  --ssh-pub ~/.ssh/id_ed25519.pub \
  --challenge CHG-20261206-150000-abcd1234 \
  --sig ./challenge.sig \
  --hardware "32-core Linux / 64GB RAM" \
  --experience "Lean 4 formalization" \
  --statement "Interested in discharging S1 proof goals." \
  --json
```

### Step 4: Review Applications, Redeem Invites & Leave Cleanly

Review fenced pending applications and accept, decline, redeem, or voluntarily leave:

```sh
# 1. View fenced pending applications (or add --json)
python3 cns/epic.py team applications --status pending

# 2. Accept and mint a 10-minute invite bound to the applicant's SSH key fingerprint
python3 cns/epic.py team accept-application APP-20261206-150000-a1b2c3 --role contributor --by alice

# 3. Or decline with a recorded reason and polite response snippet
python3 cns/epic.py team decline-application APP-20261206-150000-a1b2c3 --reason "Cohort full this week" --by alice

# 4. Accepted contributor redeems the fingerprint-bound invite with their matching SSH public key
~/.cns/bin/cns team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo

# 5. Any joined member can voluntarily leave the team and revoke local identity and keys
python3 cns/epic.py team leave --reason "Rotating off campaign"
```

[↑ Back to Top](#table-of-contents)

---

## 5. Full Technical Specification & Reference Details

### Zero-Server Public Portal Architecture

SwarmCNS keeps local team coordination (`cns/epic.py site serve`) strictly bound to loopback (`127.0.0.1`) and never opens an unauthenticated HTTP intake server. For public or community Metaswarms, SwarmCNS cleanly separates **static public telemetry** from **internal team operations**:

| Surface | Audience | Transport | Security Boundary |
| :--- | :--- | :--- | :--- |
| **`public-status.json`** | Public web visitors | Static host (GitHub Pages / CDN) | Positive allowlist only plus fail-closed secret, PII, and path hygiene gate |
| **`embed.html` + `cns-widget.js`** | Any external website | `<iframe>` or `<cns-progress-map>` | Zero CDN, zero `innerHTML`, Shadow DOM isolation, `https://`-only Apply CTA |
| **Contributor Applications** | Prospective contributors | GitHub Issue/PR body or CLI | Opt-in (`community.applications_enabled: true`), SSH `eos-apply` PoP, `<untrusted_application>` fencing, anti-DoS bounds |
| **Team Onboarding & Leave** | Leader & accepted members | `cns team accept-application` / `team leave` | SSH-fingerprint-bound 10-minute invites, strictly human-only escapes (blocked over MCP) |

Both the local **Overview Live Visual Progress Map** (`Subway Map | Completion Grid | Gantt Timeline` with `Color by Status` vs. `Color by Agent / User`) and the public widget bundle render the exact same zero-CDN pure-SVG map. All exported files (`public-status.json`, `cns-widget.js`, `embed.html`) are written atomically; if the fail-closed hygiene check detects any email address, API token, private key header, or local home path anywhere in the serialized output, the command aborts **before** writing `public-status.json`.

### Widget Parameters & Security Guarantees

#### Supported `embed.html` Query Parameters

| Parameter | Values | Default | Notes |
| :--- | :--- | :--- | :--- |
| `mode` | `subway`, `grid`, `gantt` | `subway` | Interactive mode switcher remains available inside the widget |
| `color` | `status`, `actor` | `status` | Color nodes/bars by card status or sanitized actor slot |
| `theme` | `auto`, `light`, `dark` | `auto` | Follows `prefers-color-scheme` when set to `auto` |
| `apply` | URL-encoded `https://...` URL | *(hidden)* | Renders **"Apply to Join Swarm"** CTA; `javascript:`, `data:`, `http://`, and `file:` URLs are rejected |
| `src` | Relative path or `https://...` URL | `./public-status.json` | Overrides JSON data source safely |

#### Shadow-DOM Widget Security Guarantees (`cns-widget.js`)

- **Zero external CDNs:** No third-party scripts, fonts, or stylesheets.
- **Zero `innerHTML`:** All DOM and SVG elements are built strictly with `document.createElement`, `document.createElementNS`, and `textContent`.
- **Shadow DOM isolation:** Styles are encapsulated inside an open Shadow Root so host page CSS never collides.
- **Strict `https://`-only CTA:** `apply-url` only renders a link when `new URL(val).protocol === "https:"` with a valid hostname and zero embedded credentials.

### Public Status JSON Schema & Fail-Closed Privacy Gate

`export_public_progress()` **never** dumps `collect_repo_snapshot()`. Instead, it builds `public-status.json` strictly through a positive allowlist:

```json
{
  "schema_version": 1,
  "generated_at": "2026-12-06T15:00:00Z",
  "project": {
    "repo_id": "my-swarm",
    "title": "My Community Swarm",
    "cns_version": "1.0.3"
  },
  "velocity": {
    "total_cards": 24,
    "done": 14,
    "in_progress": 4,
    "ready": 3,
    "blocked": 0,
    "todo": 6,
    "deferred": 0,
    "claimed": 4,
    "open_bugs": 0,
    "completion_pct": 58.3,
    "epics_total": 3,
    "epics_done": 1
  },
  "epics": [],
  "cards": [],
  "progress_map": {
    "nodes": [],
    "edges": []
  },
  "lean_sorry_burndown": {
    "available": false,
    "total_sorrys": 0,
    "proved_count": 0,
    "theorems_total": 0,
    "modules": []
  },
  "experiment_leaderboard": {
    "available": false,
    "metric_name": "",
    "metric_direction": "",
    "entries": []
  }
}
```

#### Excluded Data & Fail-Closed Hygiene Gate (`PublicExportHygieneError`)

Before writing `public-status.json`, `check_public_secret_hygiene()` scans both keys and serialized values and raises `PublicExportHygieneError` on any match:

| Privacy / Hygiene Rule | What Is Excluded or Blocked |
| :--- | :--- |
| **Private & CRM/Ops Streams** | Streams marked `private: true` or `category: ops` (including `CRM-*` cards) |
| **Internal Filesystem & State** | `repo_root`, local file paths, home directory paths, `owner_inbox`, raw card Markdown, and card `comments` |
| **Board & Governance Logs** | `.cns-board` messages, presence, moderation queue, invites, and contributor applications |
| **PII & Secrets Scan** | Email addresses, phone numbers, PEM private keys, and API tokens (`sk-`, `ghp_`, `github_pat_`, `AIza`, `AKIA`, `xox*`, JWTs) |

### GitHub Pages Auto-Refresh Workflow

Add `.github/workflows/eos-public-portal.yml` to refresh your GitHub Pages portal automatically whenever `main` advances or on a recurring cron schedule:

```yaml
name: Publish SwarmCNS Public Progress Portal

on:
  push:
    branches: ["main"]
  schedule:
    - cron: "*/30 * * * *"
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: "eos-public-pages"
  cancel-in-progress: true

jobs:
  build-and-deploy:
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install PyYAML
        run: pip install pyyaml

      - name: Export zero-PII public progress bundle
        run: python3 cns/epic.py site export-public --out ./public-site --with-embed --json

      - name: Upload Pages artifact
        uses: actions/upload-pages-artifact@v3
        with:
          path: ./public-site

      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
```

### GitHub Issue Application Intake Template

Because public portals never accept unauthenticated HTTP POSTs, prospective contributors apply through a structured GitHub Issue template (`.github/ISSUE_TEMPLATE/contributor-application.yml`) backed by SSH proof-of-possession:

```yaml
name: Contributor Swarm Application
description: Apply to join the SwarmCNS community Metaswarm (SSH proof-of-possession required)
title: "[Apply] @<your-github-handle>"
labels: ["community-application"]
body:
  - type: input
    id: github_handle
    attributes:
      label: GitHub Handle
      placeholder: "@your-handle"
    validations:
      required: true
  - type: textarea
    id: ssh_pub_key
    attributes:
      label: SSH Public Key
      description: "Ed25519 or ECDSA public key (ssh-ed25519 AAAA...)"
      render: text
    validations:
      required: true
  - type: input
    id: challenge_id
    attributes:
      label: Challenge ID
      description: "Challenge ID (CHG-...) issued by the Team Leader"
    validations:
      required: true
  - type: textarea
    id: ssh_signature
    attributes:
      label: Challenge Signature
      description: "Output of: printf '%s' '<challenge_text>' | ssh-keygen -Y sign -f ~/.ssh/id_ed25519 -n eos-apply"
      render: text
    validations:
      required: true
  - type: input
    id: hardware
    attributes:
      label: Hardware Specs
      placeholder: "e.g., 16-core Linux, 64GB RAM"
  - type: input
    id: experience
    attributes:
      label: Experience Level
      placeholder: "e.g., Lean 4 / Python / Systems"
  - type: textarea
    id: statement
    attributes:
      label: Statement of Purpose
      description: "Max 2 KB (2048 bytes). Describe which epics or cards you want to work on."
    validations:
      required: true
```

### Anti-DoS, Onboarding & Formal Membership Guarantees

#### Anti-DoS & Untrusted Input Safeguards

- **Bounded intake queue:** `.cns-board/applications.json` is capped at `<= 512 KB` total, `<= 100` pending applications, and `<= 2 KB` per statement of purpose.
- **Deduplication:** Duplicate pending applications are rejected by `(normalized_github_handle, ssh_key_fingerprint)`.
- **Sanitization & fencing:** All applicant fields pass `sanitize_untrusted_text()`, `scan_suspicious_content()`, and `<untrusted_application>` fencing with `peer_cannot_authorize_execution: true`.

#### Invite Fingerprint Binding, Voluntary Leave & Formal Verification

- **Fingerprint-bound invite redemption:** When an accepted contributor runs `team join`, `cns_board.redeem_invite()` verifies that the presented public key matches the `ssh_key_fingerprint` bound onto the invite—blocking stolen invite tokens even if leaked in a public issue thread.
- **Clean departure (`team leave`):** `team leave` strictly verifies the caller's own local identity (refusing to act on another member's handle), releases active card claims back to `todo`, drops board path reservations, marks presence offline, removes the member's key from `cns/allowed_signers`, and revokes local `.cns-local/identity.json`.
- **Human-only escapes & formal verification:** All three lifecycle escapes (`accept-application`, `decline-application`, and `team leave`) are strictly human-only (`COMMUNITY_HUMAN_ONLY_ESCAPES`) and cannot be invoked by MCP agents. Their underlying decision matrix (`CommunityMembershipMatrix.lean`, `288` states, `7` theorems) and concurrent application/revocation flow (`CnsCommunityApplicationFlow.tla`, `401` states) are formally verified in EOS.

[↑ Back to Top](#table-of-contents)

---

## Related Documentation

- [Security Policy](../../SECURITY.md) — Out-of-repo trust boundary, fail-closed public exports, and human-only escapes
- [SwarmCNS User Guide](../USER_GUIDE.md) — Core repository workflow, card lifecycle, and verification
- [SwarmCNS FAQ](../FAQ.md) — Common questions on multi-user Metaswarms and portals
- [SwarmCNS Vocabulary](../VOCABULARY.md) — Definitions of SwarmCNS terms
- [Verification Matrix](../VERIFICATION.md) — Lean 4, TLA+, and regression test coverage
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md) — Invites, hidden Git control refs, and moderation
- [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md) — Hardened OCI sandboxes and SETI@home contribution quotas
- [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md) — 4-layer Verification Pyramid (`CommunityMembershipMatrix.lean` and `CnsCommunityApplicationFlow.tla`)

[↑ Back to Top](#table-of-contents)
