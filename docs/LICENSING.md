# SwarmCNS™ Licensing Guide

This plain-English guide explains what you can and cannot do with **SwarmCNS™** (`FSL-1.1-Apache-2.0` Core + `Apache-2.0` Edge), why SwarmCNS uses Fair Source rather than a traditional OSI open-source license, and how commercial licensing works.

> **Disclaimer:** This guide is a plain-English summary for developers, legal reviewers, and enterprise teams. The legally binding terms are in [LICENSE](../LICENSE) (`FSL-1.1-ALv2`) and [LICENSE-APACHE](../LICENSE-APACHE) (`Apache-2.0`).

## Table of Contents

1. [What Fair Source (`FSL-1.1-Apache-2.0`) Means](#what-fair-source-fsl-11-apache-20-means)
2. [Core vs. Edge vs. Historical Releases](#core-vs-edge-vs-historical-releases)
3. [What You CAN Do (Free Forever)](#what-you-can-do-free-forever)
4. [What You CANNOT Do Without a Commercial License](#what-you-cannot-do-without-a-commercial-license)
5. [Future Commercial & Premium Products](#future-commercial--premium-products)
6. [Commercial Licenses, Enterprise Support & Contributions](#commercial-licenses-enterprise-support--contributions)

---

## What Fair Source (`FSL-1.1-Apache-2.0`) Means

SwarmCNS Core is **Fair Source** under the **[Functional Source License, Version 1.1, ALv2 Future License (`FSL-1.1-Apache-2.0`)](../LICENSE)** (SPDX: `FSL-1.1-ALv2`, `Copyright (c) 2026 Nova Spivack`) — see [fsl.software](https://fsl.software) and [fair.io](https://fair.io).

- **Fair Source, never "OSI Open Source":** SwarmCNS Core is **source-available Fair Source**, not an OSI-approved open-source license, because it restricts competing commercial offerings during a rolling 2-year window.
- **Free for all non-competing use:** Individuals, researchers, startups, and enterprises can read the full source code, inspect every security and formal-verification claim, modify the code internally, and run unlimited agent fleets for free.
- **Automatic conversion to `Apache-2.0` after 2 years:** Every SwarmCNS Core release **automatically and irrevocably converts to `Apache-2.0`** on the second anniversary of its release date. That eliminates long-term vendor lock-in while preventing third parties from taking the latest SwarmCNS releases and selling a competing clone or hosted wrapper.

[↑ Back to Top](#table-of-contents)

---

## Core vs. Edge vs. Historical Releases

SwarmCNS splits licensing cleanly so that repository-touching CI templates, Actions, and IDE plugins carry zero Fair Source friction in any codebase:

| Component | Scope in Repository | License | Notes |
| :--- | :--- | :--- | :--- |
| **SwarmCNS Core** | `framework/`, `modules/`, `swarmcns_pkg/`, CLI (`cns` / `scns` / `swarmcns` / `cns-mcp`), `instructions/`, `docs/` | **`FSL-1.1-Apache-2.0`** (`FSL-1.1-ALv2`) | Free for all non-competing use; each release auto-converts to `Apache-2.0` after **2 years** ([LICENSE](../LICENSE)). |
| **SwarmCNS Edge** | `actions/cns-proof-check/`, `plugins/`, `examples/ci/` | **`Apache-2.0`** | Permissive OSI open-source license from day 1 so any open-source or proprietary repo can adopt CI Actions, IDE plugins, and workflow templates freely ([LICENSE-APACHE](../LICENSE-APACHE)). |
| **Historical Releases (`<= v1.10.x`)** | Legacy releases `<= v1.10.x` published under the legacy name (`novaspivack/eos`) | **`AGPL-3.0-only`** | Historical releases `<= v1.10.x` remain irrevocably licensed under `AGPL-3.0-only`. |

[↑ Back to Top](#table-of-contents)

---

## What You CAN Do (Free Forever)

Under `FSL-1.1-Apache-2.0` and `Apache-2.0`, you can freely do all of the following at **$0** cost and with no seat limits:

- **Personal, academic, and research use:** Install, run, study, and modify SwarmCNS for personal projects, universities, open research, and non-commercial education.
- **Unlimited internal company & enterprise use:** Deploy SwarmCNS across any number of internal engineers, repositories, CI/CD pipelines, and AI agent fleets at any scale inside startups, enterprises, and organizations.
- **Internal modifications and custom workflows:** Fork, patch, and customize SwarmCNS Core internally — including writing internal modules, blueprints, mandates, and MCP integrations — for your own teams.
- **Build and sell your own non-competing products:** Use SwarmCNS internally as your engineering and coordination control plane to build, test, and ship your own commercial software, AI applications, or services that do not compete with SwarmCNS.
- **Professional services for licensed users:** Provide consulting, integration, or setup services to a client who uses SwarmCNS internally in compliance with the license.
- **Use Edge plugins, Actions, and CI templates anywhere:** Drop `actions/cns-proof-check/`, `plugins/`, and `examples/ci/` into any public or private repository under **`Apache-2.0`**.

[↑ Back to Top](#table-of-contents)

---

## What You CANNOT Do Without a Commercial License

During the rolling **2-year FSL window** for each release, third parties **CANNOT** use SwarmCNS Core for a Competing Use without first obtaining a separate commercial license from the Licensor:

- **No competing commercial or premium products:** You cannot build, offer, or sell competing commercial or premium products, paid add-on platforms, or proprietary commercial offerings built on top of SwarmCNS Core.
- **No hosted or managed SaaS competitors:** You cannot run a hosted, multi-tenant, or managed SwarmCNS service — or any commercial agent-coordination SaaS — that makes SwarmCNS Core available to external customers as a product or service.
- **No reselling or white-labeling:** You cannot rebrand, repackage, or white-label SwarmCNS Core as a competing commercial agent coordination, workflow, or governance platform.
- **No OEM embedding in competing products:** You cannot OEM-embed SwarmCNS Core inside a competing commercial developer tool, IDE harness, or commercial agent platform during the 2-year FSL window.

> **Exclusivity on commercial SwarmCNS offerings:** During the rolling 2-year FSL window, **only the Licensor (SwarmCNS) or commercially licensed partners** can offer commercial or premium SwarmCNS products, hosted services, or paid add-on platforms built on the Core — while any company can freely use SwarmCNS internally to build its own non-competing products.

[↑ Back to Top](#table-of-contents)

---

## Future Commercial & Premium Products

We plan to build **optional commercial and premium products, managed offerings, and enterprise add-ons** on top of the Fair Source core in the future, while **keeping the SwarmCNS core free for personal, academic, research, and internal company/enterprise use**.

- **Core stays free for non-competing use:** Solo developers, researchers, and engineering teams using SwarmCNS internally will continue to have full access to the source-available Fair Source core (with every release aging into `Apache-2.0` after 2 years).
- **Protected commercial ecosystem:** During each release's 2-year FSL window, third parties may not launch competing commercial/premium products, hosted/managed services, or paid add-on platforms on top of SwarmCNS Core without a commercial license — only the Licensor (SwarmCNS) or commercially licensed partners may offer those commercial/premium products and services on the Core.

[↑ Back to Top](#table-of-contents)

---

## Commercial Licenses, Enterprise Support & Contributions

- **Commercial licenses & OEM / partner inquiries:** Companies, developer-tool vendors, and OEMs seeking commercial distribution rights, competing-use rights, white-label/OEM embedding, hosted-service rights, or enterprise support can contact **[support@swarmcns.ai](mailto:support@swarmcns.ai)**.
- **External pull requests (`CLA.md`):** Contributors retain copyright ownership of their contributions and agree to the plain-English **[Contributor License Agreement (`CLA.md`)](../CLA.md)** so the Project Maintainer can distribute SwarmCNS under `FSL-1.1-Apache-2.0`, `Apache-2.0`, and commercial dual-license terms. See **[CONTRIBUTING.md](../CONTRIBUTING.md)** for details.
- **Security & operational boundaries:** See **[SECURITY.md](../SECURITY.md)** and **[Architecture](ARCHITECTURE.md)**.

[↑ Back to Top](#table-of-contents)
