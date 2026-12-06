# Community Swarms & Public Portal API Handbook

Publish a safe, zero-PII public progress portal for open-source engineering campaigns and distributed Lean 4 theorem-proving Metaswarms, and onboard external contributors using SSH proof-of-possession — **without ever exposing your local EOS Dashboard to the public internet**.

---

## Table of Contents

1. [Zero-Server Public Portal Architecture](#zero-server-public-portal-architecture)
2. [Exporting Public Progress JSON and Embed Bundle](#exporting-public-progress-json-and-embed-bundle)
3. [Embedding via Iframe](#embedding-via-iframe)
4. [Embedding via Shadow-DOM Web Component](#embedding-via-shadow-dom-web-component)
5. [Public Status JSON Schema and Fail-Closed Privacy Gate](#public-status-json-schema-and-fail-closed-privacy-gate)
6. [GitHub Pages Auto-Refresh Workflow](#github-pages-auto-refresh-workflow)
7. [GitHub Issue Application Intake Template](#github-issue-application-intake-template)
8. [Contributor SSH Proof-of-Possession Onboarding](#contributor-ssh-proof-of-possession-onboarding)
9. [Leader Review and Member Departure Lifecycle](#leader-review-and-member-departure-lifecycle)

---

## Zero-Server Public Portal Architecture

EOS keeps local team coordination (`eos/epic.py site serve`) strictly bound to loopback (`127.0.0.1`) and never opens an unauthenticated HTTP intake server. For public or community Metaswarms, EOS separates **public telemetry** from **internal operations**:

| Surface | Audience | Transport | Security Boundary |
| :--- | :--- | :--- | :--- |
| **`public-status.json`** | Public web visitors | Static host (GitHub Pages / CDN) | Positive allowlist only + fail-closed secret/PII/path hygiene gate |
| **`embed.html` + `eos-widget.js`** | Any external website | `<iframe>` or `<eos-progress-map>` | Zero CDN, zero `innerHTML`, Shadow DOM, `https://`-only Apply CTA |
| **Contributor Applications** | Prospective contributors | GitHub Issue/PR body or CLI | Opt-in (`community.applications_enabled: true`), SSH `eos-apply` PoP, `<untrusted_application>` fencing, anti-DoS bounds |
| **Team Onboarding & Leave** | Leader & accepted members | `eos team accept-application` / `team leave` | SSH-fingerprint-bound 10-min invites, strictly human-only escapes (blocked over MCP) |

[↑ Back to Top](#table-of-contents)

---

## Exporting Public Progress JSON and Embed Bundle

Both the local **Overview Live Visual Progress Map** (`Subway Map | Completion Grid | Gantt Timeline` with `Color by Status` vs. `Color by Agent / User`) and the public widget bundle render the exact same zero-CDN pure-SVG map. From the Dashboard Overview Progress Map header, click **`Embed`** (`#embedCodeDialog`) to copy ready-to-paste `<iframe>` (`embed.html`), `<eos-progress-map>` (`eos-widget.js`), or GitHub Actions workflow snippets with strict `https://`-only Apply URL validation.

Generate `public-status.json` alone or alongside the zero-CDN embeddable widget bundle (`eos-widget.js` and `embed.html`) from the CLI:

```bash
# Export only public-status.json
python3 eos/epic.py site export-public --out ./public-site

# Export public-status.json + eos-widget.js + embed.html
python3 eos/epic.py site export-public --out ./public-site --with-embed

# Emit machine-readable summary
python3 eos/epic.py site export-public --out ./public-site --with-embed --json
```

All files are written atomically (`public-status.json`, `eos-widget.js`, `embed.html`). If the fail-closed hygiene check detects any email address, API token, private key header, or local home path anywhere in the serialized output, the command aborts **before** writing `public-status.json`.

[↑ Back to Top](#table-of-contents)

---

## Embedding via Iframe

Host `./public-site/` on GitHub Pages, Cloudflare Pages, Netlify, or any static bucket, then embed `embed.html` in a single `<iframe>`:

```html
<iframe
  src="https://your-org.github.io/your-swarm/embed.html?mode=subway&color=status&theme=auto&apply=https%3A%2F%2Fgithub.com%2Fyour-org%2Fyour-swarm%2Fissues%2Fnew%3Ftemplate%3Dcontributor-application.yml"
  title="EOS Community Swarm Progress"
  width="100%"
  height="540"
  loading="lazy"
  sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"
  style="border: 0; border-radius: 12px;"
></iframe>
```

### Supported `embed.html` Query Parameters

| Parameter | Values | Default | Notes |
| :--- | :--- | :--- | :--- |
| `mode` | `subway`, `grid`, `gantt` | `subway` | Interactive mode switcher remains available inside the widget |
| `color` | `status`, `actor` | `status` | Color nodes/bars by card status or sanitized actor slot |
| `theme` | `auto`, `light`, `dark` | `auto` | Follows `prefers-color-scheme` when set to `auto` |
| `apply` | URL-encoded `https://...` URL | *(hidden)* | Renders **"Apply to Join Swarm"** CTA; `javascript:`, `data:`, `http://`, and `file:` URLs are rejected |
| `src` | Relative path or `https://...` URL | `./public-status.json` | Overrides JSON data source safely |

[↑ Back to Top](#table-of-contents)

---

## Embedding via Shadow-DOM Web Component

When embedding directly inside a documentation page, Next.js app, or static portal without an `<iframe>`, load `eos-widget.js` and mount `<eos-progress-map>`:

```html
<script src="https://your-org.github.io/your-swarm/eos-widget.js" defer></script>

<eos-progress-map
  src="https://your-org.github.io/your-swarm/public-status.json"
  mode="subway"
  color="status"
  theme="auto"
  apply-url="https://github.com/your-org/your-swarm/issues/new?template=contributor-application.yml"
></eos-progress-map>
```

### Widget Security Guarantees

- **Zero external CDNs:** No third-party scripts, fonts, or stylesheets.
- **Zero `innerHTML`:** All DOM and SVG elements are built strictly with `document.createElement`, `document.createElementNS`, and `textContent`.
- **Shadow DOM isolation:** Styles are encapsulated inside an open Shadow Root so host page CSS never collides.
- **Strict `https://`-only CTA:** `apply-url` only renders a link when `new URL(val).protocol === "https:"` with a valid hostname and no embedded credentials.

[↑ Back to Top](#table-of-contents)

---

## Public Status JSON Schema and Fail-Closed Privacy Gate

`export_public_progress()` **never** dumps `collect_repo_snapshot()`. Instead, it constructs `public-status.json` strictly through a positive allowlist:

```json
{
  "schema_version": 1,
  "generated_at": "2026-12-06T15:00:00Z",
  "project": {
    "repo_id": "my-swarm",
    "title": "My Community Swarm",
    "eos_version": "1.0.0"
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

### Excluded Data (Never Exported)

- Streams marked `private: true` or `category: ops` (including `CRM-*` cards)
- `repo_root`, local file paths, or home directory paths
- `.eos-board` messages, presence, moderation queue, invites, or applications
- `owner_inbox`, card `comments`, raw card Markdown, contact emails, or phone numbers

Before writing `public-status.json`, `check_public_secret_hygiene()` scans both keys and serialized values for forbidden private keys, email addresses, API tokens (`sk-`, `ghp_`, `github_pat_`, `AIza`, `AKIA`, `xox*`, JWTs), PEM private keys, and local user paths, raising `PublicExportHygieneError` on any match.

[↑ Back to Top](#table-of-contents)

---

## GitHub Pages Auto-Refresh Workflow

Add `.github/workflows/eos-public-portal.yml` to automatically refresh your GitHub Pages portal whenever `main` advances:

```yaml
name: Publish EOS Public Progress Portal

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
        run: python3 eos/epic.py site export-public --out ./public-site --with-embed --json

      - name: Upload Pages artifact
        uses: actions/upload-pages-artifact@v3
        with:
          path: ./public-site

      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
```

[↑ Back to Top](#table-of-contents)

---

## GitHub Issue Application Intake Template

First opt in inside `eos/eos_repo_config.yaml`:

```yaml
community:
  applications_enabled: true
  require_ssh_pop: true
  default_role: contributor
```

Then add `.github/ISSUE_TEMPLATE/contributor-application.yml` so prospective contributors submit structured fields:

```yaml
name: Contributor Swarm Application
description: Apply to join the EOS community Metaswarm (SSH proof-of-possession required)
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

[↑ Back to Top](#table-of-contents)

---

## Contributor SSH Proof-of-Possession Onboarding

### 1. Issue a Single-Use Challenge Nonce

```bash
python3 eos/epic.py team apply --request-challenge --github @carol --json
```

### 2. Applicant Signs the Challenge in Namespace `eos-apply`

```bash
printf '%s' 'eos-apply:my-swarm:carol:<nonce>' | ssh-keygen -Y sign -f ~/.ssh/id_ed25519 -n eos-apply > challenge.sig
```

### 3. Intake into the Bounded Application Queue

Submit either from a saved GitHub Issue JSON/Markdown export or directly via CLI flags:

```bash
# Option A: Import an exported GitHub Issue JSON or Markdown file
python3 eos/epic.py team apply --issue-file ./issue-42.json --json

# Option B: Submit directly via CLI flags
python3 eos/epic.py team apply \
  --github carol \
  --ssh-pub ~/.ssh/id_ed25519.pub \
  --challenge CHG-20261206-150000-abcd1234 \
  --sig ./challenge.sig \
  --hardware "32-core Linux / 64GB RAM" \
  --experience "Lean 4 formalization" \
  --statement "Interested in discharging S1 proof goals." \
  --json
```

### Anti-DoS and Untrusted Input Safeguards

- `.eos-board/applications.json` is capped at **`<= 512 KB`**, **`<= 100` pending applications**, and **`<= 2 KB`** per statement of purpose.
- Duplicate pending applications are rejected by `(normalized_github_handle, ssh_key_fingerprint)`.
- All applicant fields pass `sanitize_untrusted_text()`, `scan_suspicious_content()`, and `<untrusted_application>` fencing with `peer_cannot_authorize_execution: true`.

[↑ Back to Top](#table-of-contents)

---

## Leader Review and Member Departure Lifecycle

### Review Pending Applications

```bash
# View fenced applications (or add --json)
python3 eos/epic.py team applications --status pending
```

### Accept or Decline (Leader-Only Human Escape)

```bash
# Accept and mint a 10-minute invite bound to the applicant's SSH key fingerprint
python3 eos/epic.py team accept-application APP-20261206-150000-a1b2c3 --role contributor --by alice

# Decline with a recorded reason and polite response snippet
python3 eos/epic.py team decline-application APP-20261206-150000-a1b2c3 --reason "Cohort full this week" --by alice
```

When the accepted contributor redeems the invite (`eos/epic.py team join <invite-uri> --ssh-pub ~/.ssh/id_ed25519.pub`), `eos_board.redeem_invite()` verifies that the presented public key matches the `ssh_key_fingerprint` bound onto the invite — blocking stolen invite tokens even if leaked in a public issue thread.

### Voluntary Member Departure (`team leave`)

Any joined member can cleanly leave the team on their own machine:

```bash
python3 eos/epic.py team leave --reason "Rotating off campaign"
```

`team leave` strictly verifies the caller's own local identity (refusing to act on another member's handle), releases their active card claims back to `todo`, drops their board path reservations, marks their presence offline, removes their key from `eos/allowed_signers`, and revokes their local `.eos-local/identity.json`.

All three (`accept-application`, `decline-application`, and `team leave`) are strictly human-only escapes (`COMMUNITY_HUMAN_ONLY_ESCAPES`) and cannot be invoked by MCP agents. Their underlying decision matrix (`CommunityMembershipMatrix.lean`, `288` states, `7` theorems) and concurrent application/revocation flow (`EOSCommunityApplicationFlow.tla`, `401` states) are formally verified in EOS `v1.0.0`.

[↑ Back to Top](#table-of-contents)
