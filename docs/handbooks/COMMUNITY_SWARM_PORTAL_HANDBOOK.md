# Community Swarms & Public Portal API Handbook

Publish a zero-PII public progress portal for open-source engineering campaigns or distributed Lean 4 theorem-proving Metaswarms, and onboard external contributors using SSH proof-of-possession — without ever exposing your local EOS Dashboard to the public internet. This guide is for community maintainers, open-source Team Leaders, and external contributors.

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
10. [Related Documentation](#related-documentation)

---

## Zero-Server Public Portal Architecture

EOS keeps local team coordination (`eos/epic.py site serve`) strictly bound to loopback (`127.0.0.1`) and never opens an unauthenticated HTTP intake server. For public or community Metaswarms, EOS cleanly separates **static public telemetry** from **internal team operations**:

| Surface | Audience | Transport | Security Boundary |
| :--- | :--- | :--- | :--- |
| **`public-status.json`** | Public web visitors | Static host (GitHub Pages / CDN) | Positive allowlist only plus fail-closed secret, PII, and path hygiene gate |
| **`embed.html` + `eos-widget.js`** | Any external website | `<iframe>` or `<eos-progress-map>` | Zero CDN, zero `innerHTML`, Shadow DOM isolation, `https://`-only Apply CTA |
| **Contributor Applications** | Prospective contributors | GitHub Issue/PR body or CLI | Opt-in (`community.applications_enabled: true`), SSH `eos-apply` PoP, `<untrusted_application>` fencing, anti-DoS bounds |
| **Team Onboarding & Leave** | Leader & accepted members | `eos team accept-application` / `team leave` | SSH-fingerprint-bound 10-minute invites, strictly human-only escapes (blocked over MCP) |

[↑ Back to Top](#table-of-contents)

---

## Exporting Public Progress JSON and Embed Bundle

Both the local **Overview Live Visual Progress Map** (`Subway Map | Completion Grid | Gantt Timeline` with `Color by Status` vs. `Color by Agent / User`) and the public widget bundle render the exact same zero-CDN pure-SVG map. From the Dashboard Overview Progress Map header, click **`Embed`** (`#embedCodeDialog`) to copy ready-to-paste `<iframe>` (`embed.html`), `<eos-progress-map>` (`eos-widget.js`), or GitHub Actions workflow snippets with strict `https://`-only Apply URL validation.

Generate `public-status.json` alone or alongside the zero-CDN embeddable widget bundle (`eos-widget.js` and `embed.html`) from the CLI:

```sh
# Export only public-status.json
python3 eos/epic.py site export-public --out ./public-site

# Export public-status.json + eos-widget.js + embed.html
python3 eos/epic.py site export-public --out ./public-site --with-embed

# Emit machine-readable export summary
python3 eos/epic.py site export-public --out ./public-site --with-embed --json
```

All files (`public-status.json`, `eos-widget.js`, `embed.html`) are written atomically. If the fail-closed hygiene check detects any email address, API token, private key header, or local home path anywhere in the serialized output, the command aborts **before** writing `public-status.json`.

[↑ Back to Top](#table-of-contents)

---

## Embedding via Iframe

Host `./public-site/` on GitHub Pages, Cloudflare Pages, Netlify, or any static bucket, then embed `embed.html` inside a single sandboxed `<iframe>`:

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

When embedding directly inside a documentation site, Next.js app, or static portal without an `<iframe>`, load `eos-widget.js` and mount `<eos-progress-map>`:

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
- **Strict `https://`-only CTA:** `apply-url` only renders a link when `new URL(val).protocol === "https:"` with a valid hostname and zero embedded credentials.

[↑ Back to Top](#table-of-contents)

---

## Public Status JSON Schema and Fail-Closed Privacy Gate

`export_public_progress()` **never** dumps `collect_repo_snapshot()`. Instead, it builds `public-status.json` strictly through a positive allowlist:

```json
{
  "schema_version": 1,
  "generated_at": "2026-12-06T15:00:00Z",
  "project": {
    "repo_id": "my-swarm",
    "title": "My Community Swarm",
    "eos_version": "1.0.3"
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

### Excluded Data & Fail-Closed Hygiene Gate (`PublicExportHygieneError`)

Before writing `public-status.json`, `check_public_secret_hygiene()` scans both keys and serialized values and raises `PublicExportHygieneError` on any match:

| Privacy / Hygiene Rule | What Is Excluded or Blocked |
| :--- | :--- |
| **Private & CRM/Ops Streams** | Streams marked `private: true` or `category: ops` (including `CRM-*` cards) |
| **Internal Filesystem & State** | `repo_root`, local file paths, home directory paths, `owner_inbox`, raw card Markdown, and card `comments` |
| **Board & Governance Logs** | `.eos-board` messages, presence, moderation queue, invites, and contributor applications |
| **PII & Secrets Scan** | Email addresses, phone numbers, PEM private keys, and API tokens (`sk-`, `ghp_`, `github_pat_`, `AIza`, `AKIA`, `xox*`, JWTs) |

[↑ Back to Top](#table-of-contents)

---

## GitHub Pages Auto-Refresh Workflow

Add `.github/workflows/eos-public-portal.yml` to refresh your GitHub Pages portal automatically whenever `main` advances or on a recurring cron schedule:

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

Because public portals never accept unauthenticated HTTP POSTs, prospective contributors apply through a structured GitHub Issue template backed by SSH proof-of-possession.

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

Requiring an SSH signature over a single-use challenge nonce proves the applicant actually controls the SSH key they submitted and prevents handle spoofing in public GitHub issues.

### 1. Issue a Single-Use Challenge Nonce

```sh
# Leader generates a single-use challenge nonce (CHG-...) for the applicant
python3 eos/epic.py team apply --request-challenge --github @carol --json
```

### 2. Applicant Signs the Challenge in Namespace `eos-apply`

```sh
# Applicant signs the challenge string with their SSH private key
printf '%s' 'eos-apply:my-swarm:carol:<nonce>' | ssh-keygen -Y sign -f ~/.ssh/id_ed25519 -n eos-apply > challenge.sig
```

### 3. Intake Into the Bounded Application Queue

Submit either from an exported GitHub Issue JSON/Markdown file or directly via CLI flags:

```sh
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

- **Bounded intake queue:** `.eos-board/applications.json` is capped at `<= 512 KB` total, `<= 100` pending applications, and `<= 2 KB` per statement of purpose.
- **Deduplication:** Duplicate pending applications are rejected by `(normalized_github_handle, ssh_key_fingerprint)`.
- **Sanitization & fencing:** All applicant fields pass `sanitize_untrusted_text()`, `scan_suspicious_content()`, and `<untrusted_application>` fencing with `peer_cannot_authorize_execution: true`.

[↑ Back to Top](#table-of-contents)

---

## Leader Review and Member Departure Lifecycle

### Review Pending Applications

```sh
# View fenced pending applications (or add --json)
python3 eos/epic.py team applications --status pending
```

### Accept or Decline (Leader-Only Human Escape)

```sh
# Accept and mint a 10-minute invite bound to the applicant's SSH key fingerprint
python3 eos/epic.py team accept-application APP-20261206-150000-a1b2c3 --role contributor --by alice

# Decline with a recorded reason and polite response snippet
python3 eos/epic.py team decline-application APP-20261206-150000-a1b2c3 --reason "Cohort full this week" --by alice
```

When the accepted contributor redeems the invite, `eos_board.redeem_invite()` verifies that the presented public key matches the `ssh_key_fingerprint` bound onto the invite — blocking stolen invite tokens even if leaked in a public issue thread:

```sh
# Accepted contributor redeems the fingerprint-bound invite with their matching SSH public key
~/.eos/bin/eos team join "eos-invite://v1/..." --ssh-pub ~/.ssh/id_ed25519.pub --repo target-repo
```

### Voluntary Member Departure (`team leave`)

Any joined member can leave the team cleanly on their own machine:

```sh
# Voluntarily leave the team and revoke local identity and keys
python3 eos/epic.py team leave --reason "Rotating off campaign"
```

`team leave` strictly verifies the caller's own local identity (refusing to act on another member's handle), releases active card claims back to `todo`, drops board path reservations, marks presence offline, removes the member's key from `eos/allowed_signers`, and revokes local `.eos-local/identity.json`.

All three lifecycle escapes (`accept-application`, `decline-application`, and `team leave`) are strictly human-only (`COMMUNITY_HUMAN_ONLY_ESCAPES`) and cannot be invoked by MCP agents. Their underlying decision matrix (`CommunityMembershipMatrix.lean`, `288` states, `7` theorems) and concurrent application/revocation flow (`EOSCommunityApplicationFlow.tla`, `401` states) are formally verified in EOS.

## Related Documentation

- [Security Policy](../../SECURITY.md)
- [EOS User Guide](../USER_GUIDE.md)
- [EOS FAQ](../FAQ.md)
- [EOS Vocabulary](../VOCABULARY.md)
- [Verification Matrix](../VERIFICATION.md)
- [Multi-User Metaswarm Admin Handbook](MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)
- [Cloud Workers & Sandbox Handbook](CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md)
- [Formal Verification Handbook](FORMAL_VERIFICATION_HANDBOOK.md)

[↑ Back to Top](#table-of-contents)
