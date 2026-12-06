# EOS Optional Module `ops`: CRM Outreach Cadence & Hard PII-Commit Guard

**Module:** `ops` · **Status:** optional, opt-in · **Installs to:** `<EOS_DIR>/modules/ops/`
(`OPS_RULES.md`, `ops.py`, `hooks.py`) and adds `ops` to `modules:` in `<EOS_DIR>/eos_repo_config.yaml`.

**When to install.** Install it in repositories running founder/team CRM, partner/investor/press outreach, recurring follow-up cadences, Chief of Staff morning briefings (`eos_ops_due`), or strict PII-commit protection on public/shared repositories.

---

## 1. Stage & Typed `CARD_SCHEMA`

Reuses the core `CRM` standing ledger stage (`pipeline_stage`, `contact`, `org`, `account`, `last_touch`, `next_due`) and adds:

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `cadence_days` | `int` | Follow-up cadence in days (`next_due = last_touch + cadence_days`) |
| `pii_redacted` | `bool` | Explicit attestation that a Git-tracked/public `CRM-*` card has zero unredacted PII |

---

## 2. CLI Commands (`epic.py ops ...`)

```sh
# Overdue & upcoming follow-ups due within 7 days
python eos/epic.py ops due --days 7 --json

# Record a touchpoint today and advance next_due automatically
python eos/epic.py ops touch CRM-01 --epic specs/EPIC_001_CRM --note "Sent follow-up memo"

# Scan Git-tracked / non-gitignored CRM-* cards for unredacted PII or secret tokens
python eos/epic.py ops pii-scan --strict
```

---

## 3. Hard PII-Commit Guard & Privacy Boundaries

1. **Private CRM lives in `.gitignore`d streams:** Keep confidential contacts, personal emails, phone numbers, and negotiation terms inside a `.gitignore`d path (such as `internal/founder-private/CRM/`) declared in `eos/eos_local_streams.yaml` (`private: true`).
2. **Hard `validate` guard:** Any Git-tracked or non-gitignored `CRM-*` card containing unredacted emails, phone numbers, SSNs, postal addresses, or secret tokens **fails `epic.py validate`**, even if `pii_redacted: true` is set. Public/tracked `CRM-*` cards must be clean of PII and set `pii_redacted: true`.
3. **Public export safety:** `ops` projections mask PII and exclude `private: true` streams; `ops` is excluded from public exports.
