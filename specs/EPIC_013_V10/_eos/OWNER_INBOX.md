# Owner Inbox — EPIC_013_V10

Human-owned directives, answers, and follow-on notes queued from the EOS Dashboard or CLI.
Agents and coordinators MUST inspect pending entries at every wave/checkpoint and acknowledge
them via `framework/epic.py inbox ack <ID> --epic specs/EPIC_013_V10`.

## OI-20261206-130529-001 — directive
- **Status:** acked
- **Card:** S2-02
- **Author:** Project Owner
- **Created:** 2026-12-06 13:05 ET
- **Message:** Owner directive before final v1.0.0 push: Wave 3 refreshed 16 screenshots in docs/images/, but 8 older Dashboard screenshots embedded in README.md were NOT recaptured and still show the pre-v1.0.0 9-tab UI (dashboard-card-actions.png, dashboard-cmd-palette.png, dashboard-dag-latest.png, dashboard-device-capacity.png, dashboard-export-menu.png, dashboard-governance.png, dashboard-inbox-tray.png, dashboard-settings.png). Please recapture those 8 screenshots at 1440x900 @2x on the live v1.0.0 Dashboard (also verifying EOS v1.0.0 badge/6-tab bar consistency across all README screenshots) and visually inspect them via read_file before pushing S2-02.
- **Acked At:** 2026-12-06 13:48 ET
- **Acked By:** coordinator

## OI-20261206-131450-001 — directive
- **Status:** acked
- **Card:** S2-02
- **Author:** Project Owner
- **Created:** 2026-12-06 13:14 ET
- **Message:** Owner visual-QA catch on README DAG screenshots: In docs/images/dashboard-dag.png (labeled 'All Epics Cluster Atlas — 152 Cards Across 16 Epics'), Wave 3 forgot to click the 'All Epics' toggle, so both dashboard-dag-latest.png (still old v0.8.8 9-tab UI) and dashboard-dag.png currently show the exact same single epic (Latest Epic: EPIC_016_OBS). When refreshing README screenshots before closing S2-02: (1) recapture dashboard-dag-latest.png with 'Latest Epic' selected on the v1.0.0 6-tab UI, AND (2) recapture dashboard-dag.png AFTER clicking 'All Epics' so all 16 epics + minimap are visibly rendered, and verify both via read_file.
- **Acked At:** 2026-12-06 13:48 ET
- **Acked By:** coordinator
